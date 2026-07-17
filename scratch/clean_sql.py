import os

file_path = r"c:\Agenda Guru baru\db_agenda_guru_updated.sql"
with open(file_path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the start and end of the duplicate block
# First block ends at line 2791 (index 2790)
# Second block starts at line 2793 (index 2792)
# Second block ends at line 4523 (index 4522)

# I'll just remove the lines from line 2792 to 4525 (indices 2791 to 4524)
new_lines = lines[:2791] + lines[4525:]

with open(file_path, 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("Duplicates removed.")
