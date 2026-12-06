from app.deps import get_chat_model


def test_get_chat_model_constructs_without_error():
    # ChatBedrockConverse valida sus parámetros al construirse (sin red):
    # visto en real que pasar bedrock_model_arn (un ARN completo) como
    # model_id sin el provider explícito falla con un ValidationError de
    # pydantic. Esta prueba no depende de AWS, solo de la construcción.
    get_chat_model.cache_clear()
    try:
        chat_model = get_chat_model()
    finally:
        get_chat_model.cache_clear()
    assert chat_model is not None
