"""Every MCP tool must answer over the real protocol, within a readable size.

Usage:
    python -m unittest discover tests
"""

import json
import sys
import unittest

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
except ImportError as exc:
    raise unittest.SkipTest('needs requirements-mcp.txt') from exc

CALLS = {
    'list_surahs': {},
    'get_ayah': {'ref': '2:255'},
    'get_ayahs': {'ref': '2'},
    'random_ayah': {},
    'surah_info': {'surah': 2},
    'get_page': {'ref': '2:255', 'lines': True},
    'get_juz': {'juz': 30},
    'get_wbw': {'ref': '2:282'},
    'get_grammar': {'ref': '2:255'},
    'find_ayah': {'query': 'sabar'},
    'study_ayah': {'ref': '2:255'},
    'get_tafsir': {'ref': '2:255'},
    'find_tafsir': {'query': 'sabar'},
    'get_findings': {'ref': '28:71'},
    'list_papers': {},
    'get_paper': {'id': 'qalb-2025'},
    'find_paper_claims': {'query': 'hati'},
    'list_claim_checks': {'verdict': 'partly'},
    'list_paper_comparisons': {},
    'list_oaths': {},
    'list_word_switches': {},
    'related_ayahs': {'ref': '2:255'},
    'similar_ayahs': {'ref': '28:71'},
    'compare_ayahs': {'ref_a': '28:71', 'ref_b': '28:72'},
    'ayahs_with_roots': {'roots': ['صبر', 'صلو']},
    'list_index_sources': {},
    'find_index_topics': {'query': 'ibadah'},
    'list_index_subtopics': {'topic': 'TOPIC'},
    'list_index_ayahs': {'topic': 'TOPIC', 'sub_topic': 'SUB'},
    'index_tags_for_ayah': {'ref': '2:255'},
    'corpus_stats': {},
    'corpus_search': {'query': 'رحم'},
    'list_roots': {'query': 'رحم'},
    'get_root': {'key': 'رحم'},
    'get_lemma': {'key': 'قَلْب'},
    'roots_for_ayah': {'ref': '2:255'},
    'find_meanings': {'query': 'hati'},
    'get_meaning': {'key': 'hati'},
    'quran_stats': {},
    'top_words': {'field': 'id', 'content_only': True},
    'find_words': {'query': 'hati'},
    'word_occurrences': {'key': 'hati'},
    'find_thesaurus_words': {'query': 'takut'},
    'get_thesaurus_word': {'word': 'فؤاد', 'examples': True},
    'compare_words': {'word_a': 'قَلْب', 'word_b': 'فُؤاد'},
    'find_classical_notes': {'query': 'قلب'},
    'get_word_field': {'word': 'بحر', 'examples': True},
    'rank_thesaurus_words': {},
    'list_hadith_books': {},
    'get_hadith': {'ref': 'bukhari:1'},
    'find_hadith': {'query': 'niat'},
    'hadith_for_ayah': {'ref': '2:187-189'},
    'ayahs_for_hadith': {'ref': 'HADITH'},
    'random_hadith': {},
    'list_sources': {},
}
MAX_CHARS = 60_000
BAD = {
    'get_ayah': {'ref': '2:999'},
    'get_ayahs': {'ref': '115'},
    'get_page': {'page': 605},
    'get_juz': {'juz': 31},
    'get_paper': {'id': 'nope'},
    'ayahs_with_roots': {'roots': ['ققق']},
    'word_occurrences': {'key': 'nope'},
    'get_thesaurus_word': {'word': 'ققق'},
    'find_tafsir': {'query': ' '},
    'compare_words': {'word_a': 'قلب', 'word_b': 'فؤاد'},
}


class McpTest(unittest.IsolatedAsyncioTestCase):
    async def test_every_tool(self) -> None:
        params = StdioServerParameters(command=sys.executable, args=['quran_mcp/server.py'])
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            names = {t.name for t in (await session.list_tools()).tools}
            self.assertEqual(names, CALLS.keys())

            async def call(name: str, args: dict):
                res = await session.call_tool(name, args)
                text = ''.join(c.text for c in res.content)
                self.assertFalse(res.isError, f'{name}: {text[:300]}')
                self.assertLess(len(text), MAX_CHARS, name)
                rows = [json.loads(c.text) for c in res.content]
                return rows[0] if len(rows) == 1 else rows

            topic = (await call('find_index_topics', {'query': 'ibadah'}))['topics'][0]['topic']
            sub = (await call('list_index_subtopics', {'topic': topic}))['sub_topics'][0]['sub_topic']
            hadith = (await call('hadith_for_ayah', {'ref': '2:187-189'}))['hadith'][0]['ref']
            fill = {'TOPIC': topic, 'SUB': sub, 'HADITH': hadith}
            for name, args in CALLS.items():
                with self.subTest(name):
                    self.assertTrue(await call(name, {k: fill.get(v, v) if isinstance(v, str) else v for k, v in args.items()}))
            for name, args in BAD.items():
                with self.subTest(f'bad {name}'):
                    self.assertTrue((await session.call_tool(name, args)).isError)

            both = await call('compare_words', {'word_a': 'قَلْب', 'word_b': 'فُؤاد'})
            self.assertEqual(both['both_in'][0]['ref'], '28:10')
            similar = await call('similar_ayahs', {'ref': '28:71'})
            self.assertEqual(similar['similar'][0]['ref'], '28:72')


if __name__ == '__main__':
    unittest.main()
