"""
Task 3 — GraphQL API Tests (countries.trevorblades.com)
Tests: valid queries, invalid codes, nested queries, over-fetching, malformed syntax
Covers: TC21 → TC25
"""
import pytest


KNOWN_COUNTRIES = [
    ("IE", "Ireland",       "EUR"),
    ("US", "United States", "USD"),
    ("GB", "United Kingdom","GBP"),
    ("DE", "Germany",       "EUR"),
    ("JP", "Japan",         "JPY"),
]


class TestValidQueries:

    @pytest.mark.parametrize("code,expected_name,expected_currency", KNOWN_COUNTRIES)
    def test_TC21_valid_country_query(self, graphql, code, expected_name, expected_currency):
        """TC21 — Valid country query returns correct name and currency."""
        resp = graphql.get_country(code)
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
        body = resp.json()
        assert "errors" not in body, f"GraphQL errors returned: {body.get('errors')}"
        country = body["data"]["country"]
        assert country is not None, f"country(code:'{code}') returned null — silent failure!"
        assert country["name"] == expected_name, (
            f"Expected '{expected_name}', got '{country['name']}'"
        )
        assert country["currency"] == expected_currency, (
            f"Expected currency '{expected_currency}', got '{country['currency']}'"
        )

    def test_country_has_languages(self, graphql):
        """Verify language list is populated for a known country."""
        resp = graphql.get_country("IE")
        country = resp.json()["data"]["country"]
        assert "languages" in country
        assert len(country["languages"]) > 0
        lang_names = [l["name"] for l in country["languages"]]
        assert "English" in lang_names, f"Expected English in IE languages, got: {lang_names}"

    def test_TC23_nested_continent_query(self, graphql):
        """TC23 — Nested query: continent → countries list returns populated array."""
        resp = graphql.get_continent_countries("EU")
        assert resp.status_code == 200
        body = resp.json()
        assert "errors" not in body
        continent = body["data"]["continent"]
        assert continent["name"] == "Europe"
        countries = continent["countries"]
        assert len(countries) > 0, "Expected countries list inside continent, got empty"
        # Verify structure of nested objects
        for c in countries[:3]:
            assert "name" in c
            assert "currency" in c


class TestSilentFailures:

    def test_TC22_invalid_country_code_returns_null(self, graphql):
        """
        TC22 — SILENT FAILURE: Invalid country code returns HTTP 200 with null data.
        GraphQL does not return an error for unknown codes — returns null instead.
        This is the key silent failure risk in the system.
        """
        resp = graphql.get_country("XX")
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
        body = resp.json()
        country = body["data"]["country"]
        assert country is None, "Expected null for invalid code 'XX'"
        # Document that this is a silent failure — downstream code must check for null
        print("\n⚠️  SILENT FAILURE CONFIRMED: country(code:'XX') returns HTTP 200 with null data")
        print("   Downstream enrichment code MUST check for null before using country fields")

    @pytest.mark.parametrize("bad_code", ["ZZ", "123", "IRELAND", "", "??"])
    def test_various_invalid_codes_all_return_null(self, graphql, bad_code):
        """All invalid country codes should return null (not an error)."""
        resp = graphql.get_country(bad_code)
        assert resp.status_code == 200
        country = resp.json()["data"]["country"]
        assert country is None, f"Expected null for code='{bad_code}', got: {country}"


class TestNegativeCases:

    def test_TC24_malformed_graphql_returns_error(self, graphql):
        """TC24 — Malformed GraphQL syntax must return HTTP 400 or errors array."""
        resp = graphql.send_invalid_query()
        body = resp.json()
        # GraphQL spec: errors are in the 'errors' array, status may be 200 or 400
        has_errors = "errors" in body and len(body["errors"]) > 0
        is_400 = resp.status_code == 400
        assert has_errors or is_400, (
            f"Expected errors array or HTTP 400 for malformed query, got: {resp.status_code} | {body}"
        )

    def test_invalid_field_returns_error(self, graphql):
        """Querying a non-existent field must return an error."""
        resp = graphql.send_invalid_field()
        body = resp.json()
        assert "errors" in body, f"Expected errors for invalid field query: {body}"


class TestOverFetching:

    def test_TC25_overfetching_vs_minimal_query(self, graphql):
        """
        TC25 — Over-fetching comparison.
        Full query fetches more data than needed.
        Minimal query is smaller — document the size difference.
        """
        minimal = graphql.get_country_minimal("US")
        full    = graphql.get_country_full("US")

        minimal_size = len(minimal.content)
        full_size    = len(full.content)

        print(f"\n📊 Over-fetching comparison for country(code:'US'):")
        print(f"   Minimal query response size: {minimal_size} bytes")
        print(f"   Full query response size:    {full_size} bytes")
        print(f"   Extra data transferred:      {full_size - minimal_size} bytes ({((full_size/minimal_size)-1)*100:.0f}% more)")

        assert full_size > minimal_size, "Full query should return more data than minimal"
        # Document: always request only what you need
        assert minimal.json()["data"]["country"]["name"] == "United States"
