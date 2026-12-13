import os
import re

def to_camel_case(name):
    parts = [p for p in name.lower().split('_') if p]
    if not parts:
        return name
    return parts[0] + ''.join(word.capitalize() for word in parts[1:])


class Splitter:

    def __init__(self, s):
        self.s = s
        self.i = 0
        self.start = 0
        self.parts = []

    def flush(self, is_code):
        self.i = min(self.i, len(self.s))
        if self.i > self.start:
            self.parts.append((self.s[self.start:self.i], is_code))
        self.start = self.i

    def code(self, interpolation=False):
        s = self.s
        depth = 0
        while self.i < len(s):
            c = s[self.i]
            if s.startswith('//', self.i):
                self.flush(True)
                while self.i < len(s) and s[self.i] != '\n':
                    self.i += 1
                self.flush(False)
            elif s.startswith('/*', self.i):
                self.flush(True)
                self.block_comment()
            elif c in '"\'':
                self.flush(True)
                self.string(raw=False)
            elif (c == 'r' and s[self.i + 1:self.i + 2] in ('"', "'")
                  and (self.i == 0 or not re.match(r'[A-Za-z0-9_$]', s[self.i - 1]))):
                self.flush(True)
                self.i += 1
                self.string(raw=True)
            elif c == '{':
                depth += 1
                self.i += 1
            elif c == '}':
                if interpolation and depth == 0:
                    return
                depth -= 1
                self.i += 1
            else:
                self.i += 1

    def block_comment(self):
        s = self.s
        depth = 0
        while self.i < len(s):
            if s.startswith('/*', self.i):
                depth += 1
                self.i += 2
            elif s.startswith('*/', self.i):
                depth -= 1
                self.i += 2
                if depth == 0:
                    break
            else:
                self.i += 1
        self.flush(False)

    def string(self, raw):
        s = self.s
        q = s[self.i]
        close = q * 3 if s.startswith(q * 3, self.i) else q
        self.i += len(close)
        while self.i < len(s):
            if s.startswith(close, self.i):
                self.i += len(close)
                break
            c = s[self.i]
            if not raw and c == '\\':
                self.i += 2
            elif not raw and s.startswith('${', self.i):
                self.i += 2
                self.flush(False)
                self.code(interpolation=True)
                self.flush(True)
                self.i += 1  # the closing '}'
            elif not raw and c == '$':
                self.i += 1
                self.flush(False)
                while self.i < len(s) and re.match(r'[A-Za-z0-9_]', s[self.i]):
                    self.i += 1
                self.flush(True)
            elif len(close) == 1 and c == '\n':
                break  # unterminated string
            else:
                self.i += 1
        self.flush(False)


def split_code(src):
    splitter = Splitter(src)
    splitter.code()
    splitter.flush(True)
    return splitter.parts


project_dir = 'lib'

pattern = re.compile(r'\b(?:const|final)\s+(?:[A-Za-z_<>]+\s+)?([A-Z_][A-Z0-9_]*)\s*=\s*[^;]+;')
enum_pattern = re.compile(r'enum\s+\w+\s*\{([^}]*)\}')

replacements = {}

for root, dirs, files in os.walk(project_dir):
    for file in files:
        if file.endswith('.dart'):
            filepath = os.path.join(root, file)
            with open(filepath, 'r', encoding='utf-8') as f:
                content = ''.join(
                    text if is_code else re.sub(r'[^\n]', ' ', text)
                    for text, is_code in split_code(f.read())
                )
                for var_name in pattern.findall(content):
                    if var_name != '_' and not var_name.startswith('_') and var_name not in replacements:
                        replacements[var_name] = to_camel_case(var_name)
                for values in enum_pattern.findall(content):
                    for value in values.split(','):
                        value = value.strip()
                        if value and value not in replacements:
                            replacements[value] = to_camel_case(value)

print("Replacements:")
for k, v in replacements.items():
    print(f"{k} → {v}")

if input("Apply ? (y/n) ").strip().lower() != 'y':
    print("Cancel")
    raise SystemExit

for root, dirs, files in os.walk(project_dir):
    for file in files:
        if file.endswith('.dart'):
            filepath = os.path.join(root, file)
            with open(filepath, 'r', encoding='utf-8') as f:
                original = f.read()
            parts = []
            for text, is_code in split_code(original):
                if is_code:
                    for old_name, new_name in replacements.items():
                        text = re.sub(r'\b' + re.escape(old_name) + r'\b', new_name, text)
                parts.append(text)
            content = ''.join(parts)
            if content != original:
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(content)
                print(f"Change file : {filepath}")

print("Done")
