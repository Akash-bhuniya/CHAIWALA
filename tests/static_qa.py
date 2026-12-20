"""Offline checks; does not substitute for integration tests."""
import ast, json, pathlib, struct, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class StaticQA(unittest.TestCase):
    def test_python(self):
        for p in (ROOT/'backend').glob('*.py'): ast.parse(p.read_text(),filename=str(p))
    def test_manifest(self):
        m=json.loads((ROOT/'public/manifest.webmanifest').read_text()); self.assertEqual(m['display'],'standalone')
        for icon in m['icons']:
            p=ROOT/'public'/icon['src'].lstrip('/'); b=p.read_bytes(); self.assertEqual(b[:8],b'\x89PNG\r\n\x1a\n'); w,h=struct.unpack('>II',b[16:24]); self.assertEqual(f'{w}x{h}',icon['sizes'])
    def test_no_secrets(self):
        for name in ('.env','.secret'): self.assertFalse((ROOT/'backend'/name).exists())
    def test_assets(self):
        for name in ('brand-light.png','offline.html','offline.css','sw.js'): self.assertGreater((ROOT/'public'/name).stat().st_size,0)
    def test_schema(self):
        s=(ROOT/'backend/schema.sql').read_text(); self.assertNotIn('INSERT INTO',s.upper()); self.assertIn('rate_windows',s)
if __name__=='__main__': unittest.main(verbosity=2)
