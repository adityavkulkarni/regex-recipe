// Full-match checker for Java. Run with: java Check.java <cases-file>
// Input: lines of base64(pattern) TAB base64(text). Output: 1, 0 or E:<error> per line.
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.HashMap;
import java.util.Map;
import java.util.regex.Pattern;

public class Check {
    public static void main(String[] args) throws Exception {
        Base64.Decoder dec = Base64.getDecoder();
        Map<String, Object> cache = new HashMap<>();
        StringBuilder out = new StringBuilder();
        for (String line : Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8)) {
            if (line.isEmpty()) continue;
            String[] parts = line.split("\t", -1);
            String p = new String(dec.decode(parts[0]), StandardCharsets.UTF_8);
            String s = new String(dec.decode(parts[1]), StandardCharsets.UTF_8);
            Object compiled = cache.get(p);
            if (compiled == null) {
                try {
                    compiled = Pattern.compile(p);
                } catch (Exception e) {
                    compiled = "E:" + e.getMessage().split("\n")[0];
                }
                cache.put(p, compiled);
            }
            if (compiled instanceof String) {
                out.append((String) compiled);
            } else {
                out.append(((Pattern) compiled).matcher(s).matches() ? "1" : "0");
            }
            out.append('\n');
        }
        System.out.print(out);
    }
}
