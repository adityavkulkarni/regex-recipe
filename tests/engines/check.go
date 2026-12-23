// Full-match checker for Go (RE2). Input: lines of base64(pattern) TAB base64(text).
// Output: one line per input: 1 (matches), 0 (no match) or E:<error>.
package main

import (
	"bufio"
	"encoding/base64"
	"fmt"
	"os"
	"regexp"
	"strings"
)

func main() {
	f, err := os.Open(os.Args[1])
	if err != nil {
		panic(err)
	}
	defer f.Close()
	sc := bufio.NewScanner(f)
	sc.Buffer(make([]byte, 1<<20), 1<<26)
	w := bufio.NewWriter(os.Stdout)
	defer w.Flush()
	cache := map[string]*regexp.Regexp{}
	errs := map[string]string{}
	for sc.Scan() {
		line := sc.Text()
		if line == "" {
			continue
		}
		parts := strings.SplitN(line, "\t", 2)
		p, _ := base64.StdEncoding.DecodeString(parts[0])
		s, _ := base64.StdEncoding.DecodeString(parts[1])
		key := string(p)
		if msg, bad := errs[key]; bad {
			fmt.Fprintln(w, "E:"+msg)
			continue
		}
		re, ok := cache[key]
		if !ok {
			re, err = regexp.Compile(`\A(?:` + key + `)\z`)
			if err != nil {
				errs[key] = err.Error()
				fmt.Fprintln(w, "E:"+err.Error())
				continue
			}
			cache[key] = re
		}
		if re.MatchString(string(s)) {
			fmt.Fprintln(w, "1")
		} else {
			fmt.Fprintln(w, "0")
		}
	}
}
