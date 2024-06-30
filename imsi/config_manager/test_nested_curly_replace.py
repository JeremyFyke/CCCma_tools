import re
from copy import deepcopy
from collections import Counter

def replace_curlies_in_dict(input_dict, replacement_dict):
    pattern = re.compile(r"{{(.*?)}}")

    def replace_in_string(s, repl_dict):
        matches = pattern.findall(s)
        for match in matches:
            value = deep_get(repl_dict, match)
            if value is not None:
                s = s.replace(f"{{{{{match}}}}}", str(value))
        return s

    def deep_get(d, key):
        if isinstance(d, dict):
            if key in d:
                return d[key]
            for k, v in d.items():
                result = deep_get(v, key)
                if result is not None:
                    return result
        elif isinstance(d, list):
            for item in d:
                result = deep_get(item, key)
                if result is not None:
                    return result
        return None

    def recursive_replace(d, repl_dict):
        if isinstance(d, dict):
            return {k: recursive_replace(v, repl_dict) for k, v in d.items()}
        elif isinstance(d, list):
            return [recursive_replace(i, repl_dict) for i in d]
        elif isinstance(d, str):
            return replace_in_string(d, repl_dict)
        else:
            return d

    def find_referenced_keys(d, pattern):
        referenced_keys = set()
        if isinstance(d, dict):
            for k, v in d.items():
                if isinstance(v, str):
                    matches = pattern.findall(v)
                    referenced_keys.update(matches)
                else:
                    referenced_keys.update(find_referenced_keys(v, pattern))
        elif isinstance(d, list):
            for item in d:
                referenced_keys.update(find_referenced_keys(item, pattern))
        return referenced_keys

    def check_for_duplicate_keys(replacement_dict, referenced_keys):
        key_counter = Counter()
        def count_keys(d):
            if isinstance(d, dict):
                for k, v in d.items():
                    if k in referenced_keys:
                        key_counter[k] += 1
                    count_keys(v)
            elif isinstance(d, list):
                for item in d:
                    count_keys(item)
        
        count_keys(replacement_dict)
        
        duplicates = [k for k, count in key_counter.items() if count > 1]
        if duplicates:
            raise ValueError(f"Duplicate keys found in replacement_dict for referenced variables: {', '.join(duplicates)}")

    referenced_keys = find_referenced_keys(input_dict, pattern)
    check_for_duplicate_keys(replacement_dict, referenced_keys)
    
    return recursive_replace(input_dict, replacement_dict)

# Example usage:
input_dict = {
    "name": "Alice",
    "info": {
        "pet": "dog",
        "nested_info": {
          #  "pet": "cat"
        }
    },
    "greeting": "Hello {{name}}",
    "nested": {
        "sentence": "Your pet is a {{pet}}",
        "list": ["Item1 {{name}}", "Item2 {{pet}}"]
    }
}

replacement_dict = {
    "name": "Alice",
    "pet": "dog",
    "nested_info": {
        "pet": "cat"
    }
}

print(replace_curlies_in_dict(input_dict, deepcopy(input_dict)))
