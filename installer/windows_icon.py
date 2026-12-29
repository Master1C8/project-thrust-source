"""Read a Windows EXE's icon group, preserving the original image bytes."""

from struct import pack, unpack_from


def application_icon(executable):
    pe_offset, = unpack_from("<I", executable, 0x3C)
    if executable[:2] != b"MZ" or executable[pe_offset:pe_offset + 4] != b"PE\0\0":
        raise ValueError("Expected a Windows executable")
    section_count, = unpack_from("<H", executable, pe_offset + 6)
    optional_size, = unpack_from("<H", executable, pe_offset + 20)
    optional = pe_offset + 24
    magic, = unpack_from("<H", executable, optional)
    directory_offset = {0x10B: 96, 0x20B: 112}[magic]
    resources, = unpack_from("<I", executable, optional + directory_offset + 16)
    sections = [unpack_from("<8xIIII", executable, optional + optional_size + 40 * i)
                for i in range(section_count)]

    def file_offset(address, size):
        for _, virtual_address, raw_size, raw_offset in sections:
            offset = address - virtual_address
            if 0 <= offset and offset + size <= raw_size:
                return raw_offset + offset
        raise ValueError("Icon data is outside the executable's sections")

    root = file_offset(resources, 16)

    def entries(directory):
        named, numbered = unpack_from("<HH", executable, directory + 12)
        return dict(unpack_from("<II", executable, directory + 16 + 8 * i)
                    for i in range(named, named + numbered))

    def directory(entry):
        if not entry & 0x80000000:
            raise ValueError("Expected an icon resource directory")
        return root + (entry & 0x7FFFFFFF)

    def data(entry):
        language, = entries(directory(entry)).values()
        address, size = unpack_from("<II", executable, root + language)
        start = file_offset(address, size)
        return executable[start:start + size]

    resource_types = entries(root)
    icon_images = entries(directory(resource_types[3]))
    group, = entries(directory(resource_types[14])).values()
    group_data = data(group)
    reserved, kind, count = unpack_from("<HHH", group_data)
    if reserved or kind != 1 or not count or len(group_data) != 6 + count * 14:
        raise ValueError("Invalid application icon group")

    index = bytearray(group_data[:6])
    images = bytearray()
    for i in range(count):
        entry = 6 + i * 14
        size, resource_id = unpack_from("<IH", group_data, entry + 8)
        image = data(icon_images[resource_id])
        if len(image) != size:
            raise ValueError("Icon group size differs from its image resource")
        index.extend(group_data[entry:entry + 12])
        index.extend(pack("<I", 6 + count * 16 + len(images)))
        images.extend(image)
    return bytes(index + images)
