from unittest.mock import patch

import pytest

from app.ai.embeddings import EMBEDDING_DIMENSIONS
from app.services.embedding_service import embed_text


@pytest.mark.parametrize(
    "text",
    ["", " ", "\n", "\t"],
)
def test_empty_embedding_text(text):
    with pytest.raises(
        ValueError,
        match="Embedding text cannot be empty",
    ):
        embed_text(text)


def test_generate_embedding():
    expected = [0.01] * EMBEDDING_DIMENSIONS

    with patch("app.services.embedding_service.get_embedding_client") as mock_client:
        client = mock_client.return_value
        client.embed_query.return_value = expected

        result = embed_text("Python Developer")

        assert len(result) == EMBEDDING_DIMENSIONS
        assert result == expected

        client.embed_query.assert_called_once_with("Python Developer")


def test_invalid_embedding_dimensions():
    with patch("app.services.embedding_service.get_embedding_client") as mock_client:
        client = mock_client.return_value
        client.embed_query.return_value = [0.1, 0.2]

        with pytest.raises(
            ValueError,
            match="Invalid embedding dimensions",
        ):
            embed_text("Python Developer")


def test_zero_vector():
    with patch("app.services.embedding_service.get_embedding_client") as mock_client:
        client = mock_client.return_value
        client.embed_query.return_value = [0.0] * EMBEDDING_DIMENSIONS

        with pytest.raises(
            ValueError,
            match="Embedding cannot be a zero vector",
        ):
            embed_text("Python Developer")
