import pytest
from services.author_filter import has_chinese_author


class TestHasChineseAuthor:
    def test_chinese_first_last_name(self):
        assert has_chinese_author([{"name": "Wei Zhang", "authorId": "1"}])

    def test_non_chinese_name(self):
        assert not has_chinese_author([{"name": "John Smith", "authorId": "2"}])

    def test_mixed_authors(self):
        authors = [
            {"name": "John Smith", "authorId": "1"},
            {"name": "Y. Wang", "authorId": "2"},
        ]
        assert has_chinese_author(authors)

    def test_last_comma_first(self):
        assert has_chinese_author([{"name": "Zhang, Wei", "authorId": "3"}])

    def test_initial_with_dot(self):
        assert has_chinese_author([{"name": "J. Li", "authorId": "4"}])

    def test_arxiv_string_format(self):
        assert has_chinese_author(["Mingyang Wang"])
        assert has_chinese_author(["Haoran Chen"])
        assert not has_chinese_author(["Alice Johnson"])

    def test_single_surname_only(self):
        assert has_chinese_author([{"name": "Wang", "authorId": "5"}])

    def test_empty_authors_returns_true(self):
        assert has_chinese_author([])

    def test_none_authors_returns_true(self):
        assert has_chinese_author(None)

    def test_common_chinese_surnames(self):
        chinese = [
            "Li Wei", "Wang Fang", "Zhang Ming", "Liu Yang", "Chen Hao",
            "Yang Kai", "Zhao Lin", "Huang Lei", "Zhou Tao", "Wu Jun",
            "Xu Feng", "Sun Li", "Hu Bo", "Zhu Dan", "Gao Yuan",
            "Lin Xiao", "He Qiang", "Guo Peng", "Ma Chao", "Luo Jian",
        ]
        for name in chinese:
            assert has_chinese_author([{"name": name, "authorId": "x"}]), f"{name} should be matched"

    def test_wade_giles_variants(self):
        assert has_chinese_author([{"name": "Hsiao Ming", "authorId": "1"}])
        assert has_chinese_author([{"name": "Hsu Wei", "authorId": "2"}])
        assert has_chinese_author([{"name": "Hsieh Ping", "authorId": "3"}])

    def test_edge_cases(self):
        assert not has_chinese_author([{"name": "", "authorId": "1"}])
        assert not has_chinese_author([{"name": "A.", "authorId": "2"}])
