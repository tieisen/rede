from dataclasses import dataclass
from datetime import datetime

@dataclass
class TokenSalvo:
    """
        Token lido da tabela tokens.
    """

    sistema: str
    access_token: str
    expires_at: datetime | None
