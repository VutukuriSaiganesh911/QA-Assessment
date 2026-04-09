"""
GraphQL API Client — Geo Service (countries.trevorblades.com)
Used to enrich orders with country name, currency, and language.
"""
import time
import requests
from utils.retry import retry
from utils.logger import get_logger, log_request, log_response

GQL_URL = "https://countries.trevorblades.com/graphql"
logger = get_logger("GraphQLClient")


class GraphQLClient:
    def __init__(self, timeout=10):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})

    @retry(max_attempts=3, delay=1.0)
    def _post(self, query: str, variables: dict = None) -> requests.Response:
        payload = {"query": query}
        if variables:
            payload["variables"] = variables
        log_request(logger, "POST", GQL_URL, payload)
        start = time.time()
        resp = self.session.post(GQL_URL, json=payload, timeout=self.timeout)
        log_response(logger, resp, start)
        return resp

    def get_country(self, code: str) -> requests.Response:
        """Fetch country name, currency, emoji, and languages by ISO code."""
        query = """
        query GetCountry($code: ID!) {
          country(code: $code) {
            name
            currency
            emoji
            languages {
              name
            }
          }
        }
        """
        return self._post(query, {"code": code})

    def get_country_minimal(self, code: str) -> requests.Response:
        """Minimal query — used for over-fetching comparison test."""
        query = """
        query {
          country(code: "%s") {
            name
          }
        }
        """ % code
        return self._post(query)

    def get_country_full(self, code: str) -> requests.Response:
        """Full query — used for over-fetching comparison test."""
        query = """
        query {
          country(code: "%s") {
            name
            native
            capital
            currency
            emoji
            languages { name native }
            continent { name }
          }
        }
        """ % code
        return self._post(query)

    def get_continent_countries(self, code: str) -> requests.Response:
        """Nested query — continent → countries list."""
        query = """
        query {
          continent(code: "%s") {
            name
            countries {
              name
              currency
            }
          }
        }
        """ % code
        return self._post(query)

    def send_invalid_query(self) -> requests.Response:
        """Sends a deliberately malformed GraphQL query for negative testing."""
        return self._post("this is not valid graphql { }")

    def send_invalid_field(self) -> requests.Response:
        """Queries a non-existent field — should return GraphQL error."""
        query = "{ country(code: \"US\") { nonExistentField } }"
        return self._post(query)
