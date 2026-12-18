from pathlib import Path


def format_luau(value, indent=0):
    pad = '    ' * indent
    if isinstance(value, dict):
        inner = ''.join(f'{pad}    {k} = {format_luau(v, indent + 1)},\n' for k, v in value.items())
        return '{\n' + inner + pad + '}'
    if isinstance(value, list):
        if all(isinstance(x, (int, float)) for x in value):
            return '{ ' + ', '.join(repr(x) for x in value) + ' }'
        inner = ''.join(f'{pad}    {format_luau(v, indent + 1)},\n' for v in value)
        return '{\n' + inner + pad + '}'
    return repr(value)


def write_module(path, value):
    Path(path).write_text('return ' + format_luau(value) + '\n')
