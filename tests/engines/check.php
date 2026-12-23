<?php
// Full-match checker for PCRE (PHP preg). Input: lines of base64(pattern) TAB base64(text).
// Output: one line per input: 1 (matches), 0 (no match) or E:<error>.
$out = [];
foreach (file($argv[1], FILE_IGNORE_NEW_LINES) as $line) {
    if ($line === '') {
        continue;
    }
    [$p, $s] = explode("\t", $line, 2);
    $p = base64_decode($p);
    $s = base64_decode($s);
    // chr(1) as the delimiter, so the pattern itself never needs re-escaping.
    $result = @preg_match(chr(1) . '\A(?:' . $p . ')\z' . chr(1) . 'u', $s);
    if ($result === false) {
        $out[] = 'E:' . preg_last_error_msg();
    } else {
        $out[] = $result ? '1' : '0';
    }
}
echo implode("\n", $out), "\n";
