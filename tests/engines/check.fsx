// Full-match checker for .NET. Run with: dotnet fsi check.fsx <cases-file>
// Input: lines of base64(pattern) TAB base64(text). Output: 1, 0 or E:<error> per line.
open System
open System.Collections.Generic
open System.IO
open System.Text
open System.Text.RegularExpressions

let cache = Dictionary<string, Choice<Regex, string>>()
let out = StringBuilder()
let decode (b64: string) = Encoding.UTF8.GetString(Convert.FromBase64String b64)

for line in File.ReadAllLines(fsi.CommandLineArgs.[1]) do
    if line <> "" then
        let parts = line.Split('\t')
        let p = decode parts.[0]
        let s = decode parts.[1]
        let compiled =
            match cache.TryGetValue p with
            | true, c -> c
            | _ ->
                let c =
                    try Choice1Of2(Regex(@"\A(?:" + p + @")\z"))
                    with e -> Choice2Of2("E:" + e.Message.Split('\n').[0])
                cache.[p] <- c
                c
        match compiled with
        | Choice1Of2 r -> out.AppendLine(if r.IsMatch s then "1" else "0") |> ignore
        | Choice2Of2 err -> out.AppendLine err |> ignore

printf "%s" (out.ToString())
