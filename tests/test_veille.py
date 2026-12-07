import unittest
from unittest.mock import Mock, patch

from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

from src.veille import configured_search_profiles, is_relevant, jobstream_feed_window, make_report, parse_date, parse_rss_content, request_with_retry


class RelevanceFilterTests(unittest.TestCase):
    @patch("src.veille.time.sleep")
    @patch("src.veille.requests.get")
    def test_request_with_retry_handles_rate_limit(self, mock_get, mock_sleep):
        limited = Mock(status_code=429, headers={"Retry-After": "2"})
        success = Mock(status_code=200, headers={})
        mock_get.side_effect = [limited, success]
        result = request_with_retry("https://example.gov/feed")
        self.assertIs(result, success)
        self.assertEqual(mock_get.call_count, 2)
        mock_sleep.assert_called_once_with(2.0)
        success.raise_for_status.assert_called_once()

    def test_configured_search_profiles_include_default_and_global_languages(self):
        agent = {"query": "French and English query", "additional_searches": [
            {"language": "en", "region": "US", "query": "English query", "active": True},
            {"language": "it", "region": "IT", "query": "Italian query", "active": True},
            {"language": "de", "region": "DE", "query": "Inactive query", "active": False},
        ]}
        profiles = configured_search_profiles(agent, "SN", "fr")
        self.assertEqual(len(profiles), 3)
        self.assertEqual(profiles[0], {"language": "fr", "region": "SN", "query": "French and English query"})
        self.assertEqual(profiles[1]["query"], "English query")
        self.assertEqual(profiles[2]["language"], "it")

    def test_accepts_multilingual_employment_terms(self):
        self.assertTrue(is_relevant("emploi_international", "Ofertas de empleo para trabajadores extranjeros", ""))
        self.assertTrue(is_relevant("emploi_international", "Vagas para trabalhadores estrangeiros", ""))
        self.assertTrue(is_relevant("emploi_international", "Stellenangebote für ausländische Arbeitskräfte", ""))
        self.assertTrue(is_relevant("emploi_international", "Lavoratori stranieri e offerte di lavoro", ""))
        self.assertTrue(is_relevant("agriculture_saisonnier", "Lavoro stagionale e raccolta agricola", ""))

    def test_accepts_job_offer(self):
        self.assertTrue(is_relevant("emploi_international", "Recrutement de travailleurs étrangers", ""))

    def test_accepts_agricultural_seasonal_work(self):
        self.assertTrue(is_relevant("agriculture_saisonnier", "Seasonal farm workers wanted", ""))

    def test_accepts_scholarship(self):
        self.assertTrue(is_relevant("formation_etudes", "Bourses internationales 2027", ""))

    def test_accepts_institutional_call_for_expression_of_interest(self):
        self.assertTrue(is_relevant(
            "financements_projets",
            "Call for expression of interest",
            "The authority invites applications from eligible organisations."
        ))

    def test_rejects_general_market_article(self):
        self.assertFalse(is_relevant("formation_etudes", "Taille et croissance du marché de l'apprentissage", ""))

    def test_rejects_unrelated_health_news(self):
        self.assertFalse(is_relevant("voyage_mobilite", "Une application mobile contre le diabète gestationnel", ""))

    def test_accepts_official_migration_announcement(self):
        self.assertTrue(is_relevant(
            "immigration_visas",
            "How the government has gripped the migration system",
            "The Home Office explains its migration policy."
        ))

    def test_accepts_italian_decreto_flussi_announcement(self):
        self.assertTrue(is_relevant(
            "immigration_visas",
            "Decreto Flussi 2027: quote per lavoratori stranieri",
            "Nulla osta per lavoro stagionale e permesso di soggiorno."
        ))

    def test_accepts_work_visa_update(self):
        self.assertTrue(is_relevant("immigration_visas", "Nouvelles règles de permis de travail", ""))

    def test_official_job_feed_is_labelled_as_official_in_report(self):
        report = make_report(
            [{
                "title": "Betongarbetare till byggprojekt",
                "category": "Emploi international",
                "publisher": "Arbetsförmedlingen / JobTech",
                "source_type": "official_job_feed",
                "published_at": "2026-12-06T10:30:00+00:00",
                "status": "À CONFIRMER",
                "id": "jobtech-123",
                "url": "https://arbetsformedlingen.se/platsbanken/annonser/123",
            }],
            set(),
            [],
            "2026-12-06T22:00:00+00:00",
            90,
            [],
        )
        self.assertIn("institution officielle", report)
        self.assertNotIn("agrégateur de presse", report)

    def test_report_shows_outgoing_email_configuration(self):
        report = make_report([], set(), [], "2026-12-06T22:00:00+00:00", 90, [], [], True)
        self.assertIn("Alertes e-mail sortantes : **CONFIGURÉES**", report)

    def test_report_marks_missing_outgoing_email_secrets(self):
        report = make_report([], set(), [], "2026-12-06T22:00:00+00:00", 90, [])
        self.assertIn("À CONFIGURER — secrets GitHub manquants", report)

    def test_report_shows_source_health(self):
        report = make_report(
            [],
            set(),
            [],
            "2026-12-06T21:00:00+00:00",
            90,
            [
                {"source": "IRCC officiel", "status": "OK", "items": 7},
                {"source": "Source test", "status": "ERREUR", "items": 0},
            ],
        )
        self.assertIn("## État des sources", report)
        self.assertIn("IRCC officiel : **OK** — 7 résultat(s)", report)
        self.assertIn("Source test : **ERREUR** — 0 résultat(s)", report)

    def test_report_lists_manual_official_portals(self):
        report = make_report(
            [],
            set(),
            [],
            "2026-12-06T22:00:00+00:00",
            90,
            [],
            [
                {
                    "title": "Job Bank Canada — candidats étrangers",
                    "region": "Canada",
                    "url": "https://www.jobbank.gc.ca/trouverunemploi/candidats-etrangers?wbdisable=true",
                    "mode": "CONSULTATION_MANUELLE",
                    "active": True,
                    "note": "Filtrer les annonces ouvertes aux candidats internationaux."
                }
            ],
        )
        self.assertIn("## Portails officiels à consulter directement", report)
        self.assertIn("Job Bank Canada — candidats étrangers", report)
        self.assertIn("CONSULTATION_MANUELLE", report)
        self.assertIn("Filtrer les annonces ouvertes aux candidats internationaux.", report)

    def test_inactive_manual_portal_is_not_listed(self):
        report = make_report(
            [], set(), [], "2026-12-06T22:00:00+00:00", 90, [],
            [{"title": "Portail désactivé", "url": "https://example.gov", "active": False}],
        )
        self.assertNotIn("Portail désactivé", report)

    def test_parses_iso8601_date(self):
        parsed = parse_date("2026-12-06T10:30:00Z")
        self.assertEqual(parsed, "2026-12-06T10:30:00+00:00")

    def test_parses_official_rss_and_marks_source(self):
        xml = b"""<?xml version="1.0"?>
        <rss><channel><item>
          <title>International job recruitment event</title>
          <link>https://example.gov/jobs/event</link>
          <description>Job opportunities and employer recruitment abroad</description>
          <pubDate>Sun, 06 Dec 2026 10:00:00 GMT</pubDate>
        </item></channel></rss>"""
        agent = {"id": "emploi_international", "name": "Emploi international", "max_items": 30}
        items = parse_rss_content(xml, agent, 90, "EURES officiel", "official_rss")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], "https://example.gov/jobs/event")
        self.assertEqual(items[0]["source_type"], "official_rss")
        self.assertIn("institutionnelle officielle", items[0]["verification_note"])

    def test_parses_official_atom_feed(self):
        xml = b"""<?xml version="1.0" encoding="utf-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <title>Government immigration updates</title>
          <entry>
            <title>Canada announces new work permit measures</title>
            <link rel="alternate" href="https://www.canada.ca/en/immigration/news/work-permit.html"/>
            <summary>New immigration measures for foreign workers and employers.</summary>
            <updated>2026-12-06T10:30:00Z</updated>
          </entry>
        </feed>"""
        agent = {"id": "immigration_visas", "name": "Immigration et visas", "max_items": 30}
        items = parse_rss_content(xml, agent, 90, "IRCC — Gouvernement du Canada", "official_rss")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], "https://www.canada.ca/en/immigration/news/work-permit.html")
        self.assertEqual(items[0]["publisher"], "IRCC — Gouvernement du Canada")
        self.assertEqual(items[0]["source_type"], "official_rss")
        self.assertEqual(items[0]["published_at"], "2026-12-06T10:30:00+00:00")

    def test_jobstream_window_uses_previous_run_with_overlap(self):
        now = datetime(2026, 12, 6, 22, 30, tzinfo=timezone.utc)
        window = jobstream_feed_window("2026-12-06T22:00:00+00:00", now)
        self.assertEqual(window["date"], "2026-12-06T21:50:00")
        self.assertEqual(window["updated-before-date"], "2026-12-06T22:30:00")

    def test_jobstream_window_uses_safe_initial_lookback(self):
        now = datetime(2026, 12, 6, 22, 30, tzinfo=timezone.utc)
        window = jobstream_feed_window(None, now)
        self.assertEqual(window["date"], "2026-12-06T21:30:00")
        self.assertEqual(window["updated-before-date"], "2026-12-06T22:30:00")

    def test_jobstream_window_caps_long_outage_to_one_day(self):
        now = datetime(2026, 12, 6, 22, 30, tzinfo=timezone.utc)
        window = jobstream_feed_window("2026-11-01T00:00:00+00:00", now)
        self.assertEqual(window["date"], "2026-12-05T22:30:00")

    def test_parses_official_swedish_job_atom_feed(self):
        xml = b"""<?xml version="1.0" encoding="utf-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <title>Betongarbetare till byggprojekt</title>
            <link rel="alternate" href="https://arbetsformedlingen.se/platsbanken/annonser/123"/>
            <summary>Arbetsuppgifter inom betong och armering.</summary>
            <updated>2026-12-06T10:30:00Z</updated>
          </entry>
        </feed>"""
        agent = {"id": "emploi_international", "name": "Emploi international", "max_items": 30}
        items = parse_rss_content(xml, agent, 90, "Arbetsförmedlingen / JobTech", "official_job_feed")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source_type"], "official_job_feed")
        self.assertIn("institutionnelle officielle", items[0]["verification_note"])

    def test_rss_max_items_counts_relevant_results_not_raw_entries(self):
        xml = b"""<?xml version="1.0"?>
        <rss><channel>
          <item><title>General public news</title><link>https://example.gov/news</link><description>Unrelated item</description></item>
          <item><title>Seasonal farm worker recruitment</title><link>https://example.gov/jobs/1</link><description>Seasonal farm worker job</description></item>
        </channel></rss>"""
        agent = {"id": "agriculture_saisonnier", "name": "Agriculture", "max_items": 1}
        items = parse_rss_content(xml, agent, 90, "Test", "official_rss")
        self.assertEqual(len(items), 1)
        self.assertIn("jobs/1", items[0]["url"])

    def test_rejects_old_rss_items(self):
        old_date = format_datetime(datetime.now(timezone.utc) - timedelta(days=120), usegmt=True)
        xml = (
            '<rss><channel><item><title>International job recruitment</title>'
            '<link>https://example.gov/old</link>'
            '<description>Job opportunities and employer recruitment abroad</description>'
            f'<pubDate>{old_date}</pubDate></item></channel></rss>'
        ).encode()
        agent = {"id": "emploi_international", "name": "Emploi international", "max_items": 30}
        self.assertEqual(parse_rss_content(xml, agent, 90, "Source officielle", "official_rss"), [])


if __name__ == "__main__":
    unittest.main()


class PublicATSConnectorTests(unittest.TestCase):
    def test_normalises_greenhouse_public_job(self):
        from src.veille import _normalise_ats_jobs
        board = {"token": "xometryeurope", "company": "Xometry Europe"}
        agent = {"id": "industrie_services", "name": "Usines, logistique et services"}
        jobs = [{
            "id": 123, "title": "Warehouse Operative",
            "absolute_url": "https://example.com/jobs/123",
            "updated_at": "2026-12-06T10:00:00Z",
            "location": {"name": "Germany"},
            "content": "<p>Warehouse operative in logistics and production.</p>",
            "departments": [{"name": "Operations"}]
        }]
        items = _normalise_ats_jobs(jobs, board, agent, 90, "greenhouse")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source_type"], "direct_employer_job")
        self.assertEqual(items[0]["location"], "Germany")
        self.assertEqual(items[0]["application_url"], "https://example.com/jobs/123")

    def test_normalises_lever_public_job(self):
        from src.veille import _normalise_ats_jobs
        board = {"token": "ircagroup", "company": "IRCA Group"}
        agent = {"id": "industrie_services", "name": "Usines, logistique et services"}
        jobs = [{
            "id": "abc", "text": "Production Operator",
            "hostedUrl": "https://jobs.example/abc",
            "createdAt": 1796551200000,
            "categories": {"location": "Italy", "team": "Manufacturing"},
            "descriptionPlain": "Factory production and packaging work."
        }]
        items = _normalise_ats_jobs(jobs, board, agent, 90, "lever")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["ats_provider"], "lever")
        self.assertEqual(items[0]["company"], "IRCA Group")

    def test_rejects_unrelated_senior_role_from_direct_board(self):
        from src.veille import _normalise_ats_jobs
        board = {"token": "x", "company": "Test"}
        agent = {"id": "industrie_services", "name": "Usines, logistique et services"}
        jobs = [{
            "id": 1, "title": "Chief Financial Officer",
            "absolute_url": "https://example.com/cfo",
            "location": {"name": "France"},
            "content": "Executive leadership role in finance."
        }]
        self.assertEqual(_normalise_ats_jobs(jobs, board, agent, 90, "greenhouse"), [])



class ReliabilityRegressionTests(unittest.TestCase):
    @patch("src.veille.time.sleep")
    @patch("src.veille.requests.get")
    def test_request_with_retry_retries_network_exception(self, mock_get, mock_sleep):
        import requests
        success = Mock(status_code=200, headers={})
        mock_get.side_effect = [requests.Timeout("timeout"), success]
        result = request_with_retry("https://example.gov/feed")
        self.assertIs(result, success)
        self.assertEqual(mock_get.call_count, 2)
        mock_sleep.assert_called_once_with(3.0)

    @patch("src.veille.HISTORY_PATH")
    def test_corrupt_history_is_not_silently_replaced_with_empty_history(self, mock_path):
        from src.veille import load_history
        mock_path.exists.return_value = True
        mock_path.read_text.side_effect = __import__("json").JSONDecodeError("bad json", "{", 1)
        with self.assertRaises(RuntimeError):
            load_history()

    @patch("src.veille.request_with_retry")
    def test_lever_tries_eu_endpoint_after_global_404(self, mock_request):
        import requests
        from src.veille import collect_lever_board
        response = Mock()
        response.json.return_value = []
        error_response = Mock(status_code=404)
        error = requests.HTTPError("not found", response=error_response)
        mock_request.side_effect = [error, response]
        board = {"token": "example", "company": "Example", "region": "Europe"}
        agent = {"id": "industrie_services", "name": "Industrie"}
        self.assertEqual(collect_lever_board(board, agent, 90), [])
        self.assertIn("api.lever.co", mock_request.call_args_list[0].args[0])
        self.assertIn("api.eu.lever.co", mock_request.call_args_list[1].args[0])
