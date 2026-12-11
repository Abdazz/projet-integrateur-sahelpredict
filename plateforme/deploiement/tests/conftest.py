"""Configuration des tests du déploiement."""


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "lent: répétition complète du déploiement en local (construction des images, pile de répétition)",
    )
