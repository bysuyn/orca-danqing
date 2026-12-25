"""Run an installed imagegen CLI with flexible size validation for gpt-image 2.5/2.6 relay models.

The installed CLI whitelists only the literal id `gpt-image-2`; relay models such as
`gpt-image-2.5-sunburst` accept the same flexible sizes upstream when the local whitelist
is bypassed."""
import os
import sys

FLEXIBLE = {
    'gpt-image-2',
    'gpt-image-2.5',
    'gpt-image-2.5-sunburst',
    'gpt-image-2.5-flare',
    'gpt-image-2.6-sunburst',
    'gpt-image-2.6-flare',
}


def main():
    if len(sys.argv) < 3:
        raise SystemExit('usage: cli_run.py <image_gen.py> <args...>')
    cli_path = sys.argv[1]
    args = sys.argv[2:]
    sys.path.insert(0, os.path.dirname(os.path.abspath(cli_path)))
    import image_gen as cli

    original_validate_size = cli._validate_size
    legacy_sizes = set(getattr(cli, 'ALLOWED_LEGACY_SIZES', {'auto', '1024x1024', '1536x1024', '1024x1536'}))
    flexible_validator = getattr(cli, '_validate_gpt_image_2_size', None)

    def validate_size(size, model):
        if flexible_validator is not None and model in FLEXIBLE:
            if size == 'auto' or size not in legacy_sizes:
                flexible_validator(size)
                return
        return original_validate_size(size, model)

    cli._validate_size = validate_size
    sys.argv = [cli_path] + args
    cli.main()


if __name__ == '__main__':
    main()
