using System.IO.Compression;
using System.Text.Json;
using System.Text.RegularExpressions;
using Thrust.ExtraText;

if (args.Length > 1 && args[0] == "--verify-packs")
{
    foreach (string path in args.Skip(1))
        VerifyPack(path);
    return;
}

if (args is not [var extended, var vanilla, var fixture])
    throw new ArgumentException("Expected an extended ZIP, a plain ZIP and its source fixture.");

using var document = JsonDocument.Parse(File.ReadAllText(fixture));
var source = document.RootElement;
var nodeId = source.GetProperty("id").GetString()!;
var nodeName = source.GetProperty("name").GetString()!;
var entries = source.GetProperty("choices").EnumerateArray().ToArray();
const string native = "native shared destination";
const string exampleKey = "gene.remaining-pairs";
const string exampleSource = "Remaining Pairs: ";
const string formattedKey = "gallery.page";
const string formattedSource = "Page {0} of {1}";

ExtraText.LoadResult(true, extended);
foreach (var item in entries)
{
    var index = item.GetProperty("index").GetInt32();
    var label = item.GetProperty("text").GetString()!;
    Expect(item.GetProperty("replacement").GetString()!, ExtraText.Choice(native, nodeId, nodeName, index, label));
    Expect(native, ExtraText.Choice(native, nodeId, nodeName, index, label + " edited"));
}
Expect(native, ExtraText.Choice(native, nodeId, nodeName, -1, "unknown"));
Expect("Пар осталось: 7", ExtraText.Ui(exampleSource, exampleKey) + 7);
Expect("7 : 2", string.Format(ExtraText.Ui(formattedSource, formattedKey), 2, 7));
Expect("Other", ExtraText.Ui("Other", exampleKey));
Expect("New Save", ExtraText.Ui("New Save", "save.new"));
ExtraText.LoadResult(true, vanilla);
Expect(exampleSource, ExtraText.Ui(exampleSource, exampleKey));
ExtraText.LoadResult(true, extended);
ExtraText.LoadResult(false, extended);
Expect(exampleSource, ExtraText.Ui(exampleSource, exampleKey));
ExtraText.LoadResult(true, extended);
ExtraText.Reset();
Expect(exampleSource, ExtraText.Ui(exampleSource, exampleKey));

foreach (var broken in new[]
{
    "ui\tgood\tOriginal\tChanged\nui\tgood\tOriginal\tDuplicate\n",
    "ui\tgood\tPage {0} of {1}\tPage {0}\n",
    "ui\tgood\tPage {0} of {1}\tPage {0} then {1} and {9\n",
})
{
    try
    {
        ExtraText.Validate(new StringReader(broken));
        throw new InvalidOperationException("The malformed TSV was accepted.");
    }
    catch (FormatException) { }
}

var temporary = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N") + ".zip");
try
{
    using (var zip = ZipFile.Open(temporary, ZipArchiveMode.Create))
    using (var writer = new StreamWriter(zip.CreateEntry(ExtraText.EntryName).Open()))
    {
        writer.Write($"ui\t{exampleKey}\t{exampleSource}\tUnexpected\n");
        writer.Write("this row is invalid\n");
    }
    ExtraText.LoadResult(true, extended);
    ExtraText.LoadResult(true, temporary);
    Expect(exampleSource, ExtraText.Ui(exampleSource, exampleKey));
}
finally
{
    File.Delete(temporary);
}

Console.WriteLine($"Runtime passed {entries.Length} distinct labels at one destination, UI formatting, fallback, reset and malformed pack checks.");

static void Expect(string expected, string actual)
{
    if (expected != actual)
        throw new InvalidOperationException($"Expected {expected}, got {actual}.");
}

static void VerifyPack(string path)
{
    using var zip = ZipFile.OpenRead(path);
    using var manifest = new StreamReader(zip.GetEntry("manifest.txt")!.Open());
    bool version083d = manifest.ReadToEnd().Split('\n').Any(l => l.TrimEnd('\r') == "game_version=0.8.3d");
    string entryName = version083d ? ExtraText.EntryName083d : ExtraText.EntryName;
    Action<bool, string> load = version083d ? ExtraText.LoadResult083d : ExtraText.LoadResult;
    Action<bool, string> wrongBuild = version083d ? ExtraText.LoadResult : ExtraText.LoadResult083d;
    using var reader = new StreamReader(zip.GetEntry(entryName)!.Open());
    wrongBuild(true, path);
    Expect("Remaining Pairs: ", ExtraText.Ui("Remaining Pairs: ", "gene.remaining-pairs"));
    load(true, path);
    int choices = 0, ui = 0;
    const string fallback = "untranslated choice";
    while (reader.ReadLine() is string line)
    {
        if (line.Length == 0 || line[0] == '#')
            continue;
        var cells = line.Split('\t').Select(DecodeCell).ToArray();
        if (cells is ["choice", var id, var name, var index, var source, var translated])
        {
            int choiceIndex = int.Parse(index, System.Globalization.CultureInfo.InvariantCulture);
            if (translated.Length == 0)
                throw new InvalidDataException($"Missing translation for {id} / {name} / {index}.");
            Expect(translated, ExtraText.Choice(fallback, id, name, choiceIndex, source));
            Expect(fallback, ExtraText.Choice(fallback, id, name, choiceIndex, source + "\0"));
            choices++;
        }
        else if (cells is ["ui", var key, var original, var replacement])
        {
            if (replacement.Length == 0)
                throw new InvalidDataException($"Missing UI translation for {key}.");
            Expect(replacement, ExtraText.Ui(original, key));
            Expect(original + "\0", ExtraText.Ui(original + "\0", key));
            ui++;
        }
        else
        {
            throw new InvalidDataException($"Invalid extension row in {path}.");
        }
    }
    if (choices != (version083d ? 1071 : 1067) || (version083d ? ui < 28 : ui != 28))
        throw new InvalidDataException($"Incorrect extension coverage in {path}: {choices} choices and {ui} UI rows.");
    load(false, path);
    Expect("Remaining Pairs: ", ExtraText.Ui("Remaining Pairs: ", "gene.remaining-pairs"));
    Console.WriteLine($"{Path.GetFileName(path)}: {choices} choices, {ui} UI rows, mismatch fallback and reset passed.");
}

static string DecodeCell(string cell) => Regex.Replace(cell, @"\\(.)", match => match.Groups[1].Value switch
{
    "t" => "\t",
    "n" => "\n",
    "r" => "\r",
    "\\" => "\\",
    _ => throw new FormatException("Unsupported TSV escape.")
});
