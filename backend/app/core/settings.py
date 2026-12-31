"""Settings, read from environment variables. The defaults match compose.yaml and are for development only."""

import os
from pathlib import Path

# The application's login. It does not own the tables, so row-level security applies to it.
DATABASE_URL = os.environ.get(
    "OTI_DATABASE_URL", "postgresql+psycopg://oti_api:oti_api_dev@localhost:5432/oti"
)

# The table owner's login. Only migrations use it.
MIGRATION_DATABASE_URL = os.environ.get(
    "OTI_MIGRATION_DATABASE_URL", "postgresql+psycopg://oti_owner:oti_owner_dev@localhost:5432/oti"
)

FILE_STORAGE_DIR = Path(os.environ.get("OTI_FILE_STORAGE_DIR", "var/files"))
