import unittest

from streamer_toolbox.connections.fansly.fansly_client_check import FanslyClientCheck

# the shape in Fansly's main.js on 2026-12-11: a decoy first, the real key last
SEEN = ('this.lastCacheClear_=0,this.checkKey_=["fySzis","oybZy8"].reverse().join("-")+"-bubayf",'
        'this.currentCachedTimestamp_=0;let U=[];U.push("necvac"),U.push("govry3"),U.push("tybkYz"),'
        'this.checkKey_=U.join("-")}isValid(F){return!0}')


class TestFanslyClientCheck(unittest.TestCase):
    def test_cyrb53_gives_the_known_values(self) -> None:
        self.assertEqual(FanslyClientCheck.cyrb53("a"), 7929297801672961)  # bryc's own example
        self.assertEqual(FanslyClientCheck.cyrb53(""), FanslyClientCheck.cyrb53("", 0))

    def test_the_last_key_counts_not_the_decoy(self) -> None:
        self.assertEqual(FanslyClientCheck.key_from(SEEN), "necvac-govry3-tybkYz")

    def test_the_other_shapes_and_an_unknown_one(self) -> None:
        self.assertEqual(FanslyClientCheck.key_from('this.checkKey_=["b","a"].reverse().join("-")+"-c"}isValid('),
                         "a-b-c")
        self.assertEqual(FanslyClientCheck.key_from('this.checkKey_="plain-key"}isValid('), "plain-key")
        for js in ("nothing here", 'this.checkKey_=someFunction()}isValid('):
            with self.subTest(js=js), self.assertRaises(ValueError):
                FanslyClientCheck.key_from(js)

    def test_the_headers_for_one_call(self) -> None:
        found = FanslyClientCheck.headers("k", "/api/v1/x", "42")
        self.assertEqual(found["fansly-client-check"], format(FanslyClientCheck.cyrb53("k_/api/v1/x_42"), "x"))
        self.assertEqual(found["fansly-client-id"], "42")
        self.assertTrue(found["fansly-client-ts"].isdigit())
