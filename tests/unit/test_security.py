from app.security.pii import StreamRestitutor


def test_stream_restitutor_partial_tags():
    pii_map = {"<PERSON_1>": "Alice Smith", "<US_SSN_1>": "123-45-6789"}
    restitutor = StreamRestitutor(pii_map)

    tokens = ["Hello ", "<PER", "SON_1>", ", your SSN is ", "<US_SSN_", "1>."]
    out = "".join(restitutor.process_token(t) for t in tokens) + restitutor.flush()
    assert out == "Hello Alice Smith, your SSN is 123-45-6789."


def test_stream_restitutor_unknown_tag():
    restitutor = StreamRestitutor({})
    out = restitutor.process_token("Check <UNKNOWN> tag") + restitutor.flush()
    assert out == "Check <UNKNOWN> tag"
