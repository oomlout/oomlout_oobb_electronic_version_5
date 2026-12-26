"""Compatibility entry point for electronics tools."""
from working_populate import (apply_taxonomy, get_options, build_oomp_id, write_extras,
    SPACER_TYPES, SPACER_STYLES, WIRE_CONNECTOR_TYPES, WIRE_TRIPLE_PIN_HEADER_MULTIPLES,
    WIRE_WIDTH_DEFAULT, WIRE_HEIGHT_DEFAULT, WIRE_DEPTH_DEFAULT, WIRE_HEADER_PITCH)
import working_populate


def main(**kwargs):
    kwargs.setdefault("writer", write_extras)
    return working_populate.main(**kwargs)


if __name__ == "__main__":
    main()
