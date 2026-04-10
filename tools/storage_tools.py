# tools/storage_tools.py
# Low-level JSON read/write utilities used by all other tool modules.
#
# Functions (to be implemented):
#   read_json(filepath) -> dict
#     -> Reads and parses a JSON file; returns empty dict if file does not exist.
#
#   write_json(filepath, data)
#     -> Serialises data to JSON and writes it to filepath atomically.
#
#   append_to_list(filepath, key, item)
#     -> Reads the file, appends item to data[key], and writes it back.
