import unittest

from lab.renames import last_versions, rename


class RenamesTest(unittest.TestCase):
    def test_removed_syntax_is_written_the_new_way(self):
        self.assertEqual(
            rename("pub copy enum Face { Roman, Bold }"),
            "@derive(Copy)\npub enum Face { Roman, Bold }",
        )
        self.assertEqual(
            rename("@export\npub fn step() {}"), '@export("step")\npub fn step() {}'
        )
        self.assertEqual(rename("let n = xs.len() as f64"), "let n = xs.len().to_f64()")
        self.assertEqual(rename('"cost \\$5"'), '"cost $$5"')
        self.assertEqual(rename('"caf\\xC3\\xA9"'), '"caf\\u{e9}"')

    def test_keywords_used_as_names_get_another_name(self):
        self.assertEqual(
            rename("let region = 1\nlet area = region + 1"),
            "let area_ = 1\nlet area = area_ + 1",
        )
        self.assertEqual(rename("fn region(n: u64) {}"), "fn bounded_region(n: u64) {}")

    def test_keywords_used_as_keywords_stay(self):
        source = 'test "a" { let test = 1; assert test == 1 }'
        self.assertEqual(
            rename(source), 'test "a" { let trial = 1; assert trial == 1 }'
        )
        self.assertEqual(rename("f(move x)"), "f(move x)")

    def test_only_the_last_version_of_a_project_is_kept(self):
        rows = [("a", "v1", "1"), ("a", "v2", "2"), ("b", "v1", "3")]
        self.assertEqual(last_versions(rows), [("a", "v2", "2"), ("b", "v1", "3")])


if __name__ == "__main__":
    unittest.main()
