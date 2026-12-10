"""Small report-format safety utilities."""
def xml_safe(value):
    return ''.join(c if ord(c) in (9,10,13) or 0x20<=ord(c)<=0xd7ff or 0xe000<=ord(c)<=0xfffd or 0x10000<=ord(c)<=0x10ffff else '\ufffd' for c in value)
