import unittest

from src.veille import is_relevant


class RelevanceFilterTests(unittest.TestCase):
    def test_accepts_job_offer(self):
        self.assertTrue(is_relevant("emploi_international", "Recrutement de travailleurs étrangers", ""))

    def test_accepts_agricultural_seasonal_work(self):
        self.assertTrue(is_relevant("agriculture_saisonnier", "Seasonal farm workers wanted", ""))

    def test_accepts_scholarship(self):
        self.assertTrue(is_relevant("formation_etudes", "Bourses internationales 2027", ""))

    def test_rejects_general_market_article(self):
        self.assertFalse(is_relevant("formation_etudes", "Taille et croissance du marché de l'apprentissage", ""))

    def test_rejects_unrelated_health_news(self):
        self.assertFalse(is_relevant("voyage_mobilite", "Une application mobile contre le diabète gestationnel", ""))

    def test_accepts_work_visa_update(self):
        self.assertTrue(is_relevant("immigration_visas", "Nouvelles règles de permis de travail", ""))


if __name__ == "__main__":
    unittest.main()
