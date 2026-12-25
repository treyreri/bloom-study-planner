"""RefStr: a response field with reference text, translated to the interface language on output."""

from typing import Annotated

from pydantic import AfterValidator

from app.core.i18n import ref_text

RefStr = Annotated[str, AfterValidator(ref_text)]
