from __future__ import annotations
import csv
import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile
import threading
import unittest
from unittest import mock
import urllib.request
import wave
import paired_manifest_bridge as pb

def wav(path,seed):
    path.parent.mkdir(parents=True,exist_ok=True)
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,16000,0,"NONE","not compressed"))
        frames=[((i*seed)%1800)-900 for i in range(1600)]
        w.writeframes(struct.pack("<"+"h"*len(frames),*frames))

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def write_jsonl(path,rows):
    with path.open("w",encoding="utf-8",newline="\n") as f:
        for row in rows:f.write(json.dumps(row,ensure_ascii=False)+"\n")

def write_csv(path,fields,rows,delimiter=","):
    with path.open("w",encoding="utf-8",newline="") as f:
        out=csv.DictWriter(f,fieldnames=fields,delimiter=delimiter,lineterminator="\r\n")
        out.writeheader();out.writerows(rows)

class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="csc-bridge-tests-")
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        self.a=self.root/"engine-a";self.b=self.root/"engine-b"
        self.a.mkdir();self.b.mkdir()
        self.a_path=self.a/"a.jsonl";self.b_path=self.b/"b.csv"
        self.t_path=self.root/"targets.tsv";self.dest=self.root/"fresh"
        texts=["🧪 Ӏа, test","\u0061\u0301, quoted \"fixture\"\r\nsecond", "line\u2028fixture"]
        spans=[(2,4),(0,2),(5,12)]
        self.aa=[];self.bb=[];self.tt=[]
        for i,(text,(start,end)) in enumerate(zip(texts,spans),1):
            uid=f"pair{i}"
            rel_a=f"audio/in-{i}.wav";rel_b=f"render/out-{i}.wav"
            self.aa.append(dict(id=uid,text=text,audio_path=rel_a))
            self.bb.append(dict(id=uid,text=text,audio_path=rel_b))
            self.tt.append(dict(id=uid,target_start=start,target_end=end))
            wav(self.a/rel_a,3+i);wav(self.b/rel_b,11+i)
        # Intentional same-ID, same-PCM control; never count as independent across IDs.
        (self.b/self.bb[2]["audio_path"]).write_bytes((self.a/self.aa[2]["audio_path"]).read_bytes())
        self.write()

    def write(self):
        write_jsonl(self.a_path,self.aa)
        write_csv(self.b_path,pb.ENGINE_FIELDS,reversed(self.bb))
        write_csv(self.t_path,pb.TARGET_FIELDS,reversed(self.tt),"\t")

    def bridge(self,dry=False):return pb.bridge(self.a_path,self.b_path,self.t_path,self.a,self.b,self.dest,dry_run=dry)

    def rejected(self):
        with self.assertRaises((pb.BridgeError,ValueError)):self.bridge()
        self.assertFalse(self.dest.exists())

    def snapshots(self):
        return {str(p.relative_to(self.root)):sha(p) for p in self.root.rglob("*") if p.is_file() and not p.is_relative_to(self.dest)}

    def test_dry_run_and_exact_existing_importer(self):
        frozen=self.snapshots();r=self.bridge(True)
        self.assertFalse(self.dest.exists());self.assertEqual(frozen,self.snapshots())
        self.assertEqual((r["items"],r["identical_pcm_control_pairs"],r["different_pcm_pairs"]),(3,1,2))
        real=self.bridge();self.assertEqual(real["manifest_sha256"],r["planned_manifest_sha256"])
        data=json.loads((self.dest/"manifest.json").read_bytes())
        self.assertEqual(len(data["items"]),3)
        for actual,a,b,t in zip(data["items"],self.aa,self.bb,self.tt):
            self.assertEqual(actual["id"],a["id"]);self.assertEqual(actual["text"],a["text"])
            self.assertEqual((actual["target_start"],actual["target_end"]),(t["target_start"],t["target_end"]))
            self.assertEqual(sha(self.dest/actual["audio_a"]),sha(self.a/a["audio_path"]))
            self.assertEqual(sha(self.dest/actual["audio_b"]),sha(self.b/b["audio_path"]))
        self.assertEqual(frozen,self.snapshots())
        receipt=json.loads((self.dest/"bridge_receipt.json").read_bytes())
        self.assertEqual(receipt["verified_items"],3)
        self.assertEqual(receipt["manifest_sha256"],sha(self.dest/"manifest.json"))
        for binding,source in zip(receipt["bindings"],self.aa):
            self.assertEqual(binding["text_sha256"],hashlib.sha256(source["text"].encode()).hexdigest())
        raw=(self.dest/"bridge_receipt.json").read_text()
        self.assertNotIn(str(self.root),raw)
        self.assertNotIn("fixture",raw)

    def test_real_existing_server_http_without_rating(self):
        self.bridge()
        # This is the actual unchanged server supplied with the project.
        import server
        with server.Study(self.dest/"manifest.json",self.root/"test-ratings.jsonl") as study:
            http=server.AppServer(("127.0.0.1",0),server.Handler);http.study=study
            thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
            base="http://127.0.0.1:"+str(http.server_address[1])
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                with opener.open(base+"/",timeout=8) as r:self.assertEqual(r.status,200)
                with opener.open(base+"/api/items?reviewer=synthetic-bridge",timeout=8) as r:items=json.load(r)["items"]
                self.assertEqual(len(items),3)
                for row,a,b in zip(items,self.aa,self.bb):
                    self.assertEqual(row["text"],a["text"])
                    heard=[]
                    for k in ("audio_left","audio_right"):
                        with opener.open(base+row[k],timeout=8) as r:
                            self.assertEqual(r.status,200);heard.append(hashlib.sha256(r.read()).hexdigest())
                    self.assertEqual(sorted(heard),sorted((sha(self.a/a["audio_path"]),sha(self.b/b["audio_path"]))))
            finally:http.shutdown();http.server_close();thread.join(timeout=3)
            self.assertFalse(study.latest)

    def test_a_and_b_exact_id_set(self):
        self.bb[0]["id"]="PAIR1";self.write();self.rejected()
    def test_target_missing(self):
        self.tt.pop();self.write();self.rejected()
    def test_duplicate_casefold_id(self):
        self.aa.append(self.aa[0]|{"id":"PAIR1"});self.write();self.rejected()
    def test_literal_normalization_rejected(self):
        self.bb[1]["text"]=self.bb[1]["text"].replace("a\u0301","\u00e1");self.write();self.rejected()
    def test_literal_crlf_rejected(self):
        self.bb[1]["text"]=self.bb[1]["text"].replace("\r\n","\n");self.write();self.rejected()
    def test_combining_split_rejected(self):
        self.tt[1]["target_end"]=1;self.write();self.rejected()
    def test_bad_offsets(self):
        for v in ("-1","1.5","",99999):
            with self.subTest(v=v):
                self.tt[0]["target_start"]=v;self.write();self.rejected()
    def test_json_boolean_offset_rejected(self):
        self.t_path=self.root/"targets.jsonl";self.tt[0]["target_start"]=True
        write_jsonl(self.t_path,self.tt);self.rejected()
    def test_bad_escape_surrogate(self):
        self.a_path.write_bytes(b'{"id":"pair1","text":"\\ud800","audio_path":"clip.wav"}\n');self.rejected()
    def test_duplicate_json_key(self):
        self.a_path.write_bytes(b'{"id":"pair1","id":"pair1","text":"x","audio_path":"clip.wav"}\n');self.rejected()
    def test_extra_json_field(self):
        self.aa[0]["extra"]="ignored?";self.write();self.rejected()
    def test_bad_csv_header(self):
        self.b_path.write_text("id,text,audio_path,unknown\n",encoding="utf-8");self.rejected()
    def test_malformed_csv_columns(self):
        self.b_path.write_text('id,text,audio_path\npair1,"bad quoting,foo.wav\n',encoding="utf-8");self.rejected()
    def test_unsafe_relative_path_forms(self):
        for p in ("../outside.wav","/audio/in-1.wav",r"C:\a.wav",r"C:a.wav","audio/../in-1.wav","audio//in-1.wav","audio/./in-1.wav",r"\\server\share\file.wav","audio/CON.wav","audio/in-1.wav:alternate","audio./in-1.wav","audio/in-1.wav ","audio/in-1.mp3"):
            with self.subTest(path=p):
                self.aa[0]["audio_path"]=p;self.write();self.rejected()
    def test_in_root_symbolic_redirect_rejected(self):
        source=self.a/self.aa[0]["audio_path"];link=self.a/"alias.wav"
        try:link.symlink_to(source)
        except OSError:self.skipTest("Platform does not permit creation of ordinary file symlinks.")
        self.aa[0]["audio_path"]="alias.wav";self.write();self.rejected()
    def test_junction_redirect_rejected(self):
        if os.name!="nt":self.skipTest("Windows junction test.")
        import _winapi
        link=self.a/"alias-dir";target=(self.a/"audio").resolve()
        _winapi.CreateJunction(str(target),str(link))
        try:
            self.aa[0]["audio_path"]="alias-dir/in-1.wav";self.write();self.rejected()
        finally:
            # Remove only this verified junction, never its target directory.
            self.assertTrue(pb._reparse(link.lstat()))
            self.assertEqual(link.resolve(),target)
            self.assertTrue(link.is_relative_to(self.root))
            os.rmdir(link)
    def test_jsonl_targets_and_csv_engine_alternatives(self):
        self.t_path=self.root/"targets.jsonl";write_jsonl(self.t_path,self.tt)
        self.a_path=self.a/"a.csv";write_csv(self.a_path,pb.ENGINE_FIELDS,self.aa)
        self.bb[0]["audio_path"]=self.bb[0]["audio_path"].replace("/","\\")
        self.b_path=self.b/"b.jsonl";write_jsonl(self.b_path,self.bb)
        out=self.bridge();self.assertEqual(out["verified_items"],3)
    def test_case_reserved_id(self):
        self.aa[0]["id"]="NUL";self.bb[0]["id"]="NUL";self.tt[0]["id"]="NUL";self.write();self.rejected()
    def test_truncated_wav(self):
        p=self.a/self.aa[0]["audio_path"];p.write_bytes(p.read_bytes()[:-12]);self.rejected()
    def test_duplicate_raw_across_ids(self):
        p=self.a/self.aa[1]["audio_path"];p.write_bytes((self.a/self.aa[0]["audio_path"]).read_bytes());self.rejected()
    def test_duplicate_pcm_header_only_variation_across_ids(self):
        p=self.a/self.aa[1]["audio_path"];raw=bytearray((self.a/self.aa[0]["audio_path"]).read_bytes())
        raw+=b"JUNK"+struct.pack("<I",4)+b"extra"[:4]
        struct.pack_into("<I",raw,4,len(raw)-8);p.write_bytes(raw)
        self.assertNotEqual(sha(p),sha(self.a/self.aa[0]["audio_path"]));self.rejected()
    def test_hardlink_reuse_across_ids(self):
        p=self.b/self.bb[1]["audio_path"];p.unlink()
        os.link(self.a/self.aa[0]["audio_path"],p);self.rejected()
    def test_no_overwrite(self):
        self.dest.mkdir();sentinel=self.dest/"keep.txt";sentinel.write_text("keep")
        with self.assertRaises(pb.BridgeError):self.bridge()
        self.assertEqual(sentinel.read_text(),"keep");self.assertEqual(list(self.dest.iterdir()),[sentinel])
    def test_manifest_changes_between_preflight_and_copy(self):
        original=pb._disk_check
        def changed(out,total):
            original(out,total);self.a_path.write_bytes(self.a_path.read_bytes()+b"\n")
        with mock.patch.object(pb,"_disk_check",side_effect=changed):self.rejected()
    def test_wav_changes_between_preflight_and_copy(self):
        original=pb._disk_check
        def changed(out,total):
            original(out,total);p=self.a/self.aa[0]["audio_path"];wav(p,97)
        with mock.patch.object(pb,"_disk_check",side_effect=changed):self.rejected()

if __name__=="__main__":unittest.main()
