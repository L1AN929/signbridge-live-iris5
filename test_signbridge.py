import unittest, server

class TestSignBridge(unittest.TestCase):
    def test_model_router(self):
        self.assertEqual(server.route_iris5_model("kiosk", 250), "iris.5.glimpse")
        self.assertEqual(server.route_iris5_model("clinic", 500), "iris.5.glance")
        self.assertEqual(server.route_iris5_model("lecture", 850), "iris.5.view")
        self.assertEqual(server.route_iris5_model("clinic", 1400), "iris.5.gaze")

    def test_srt_and_vtt_export(self):
        segs = server.SANDBOX_SEGMENTS["clinic"]
        srt = server.format_srt(segs)
        vtt = server.format_vtt(segs)
        self.assertIn("00:00:00,000 --> 00:00:03,400", srt)
        self.assertIn("WEBVTT", vtt)
        self.assertIn("penicillin", vtt)

    def test_zero_hardcoded_key_sandbox(self):
        res, mode = server.proxy_signspeak("GET", "/models")
        self.assertIsNone(res)
        self.assertIn("SANDBOX_MODE", mode)

if __name__ == "__main__":
    unittest.main()
