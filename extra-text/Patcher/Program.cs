using System.IO.Compression;
using System.Text;
using Mono.Cecil;
using Thrust.ExtraText;

try
{
    switch (args)
    {
        case ["patch", var input, var output]:
            BuildPatch(input, output);
            break;
        case ["patch-tmp", var tmp, var layout, var result]:
            TmpScriptPatch.Write(tmp, layout, result);
            break;
        case ["patch-interface", var game, var surfaces, var result]:
            InterfacePatch.Write(game, surfaces, result);
            break;
        case ["extract-shape-map", var input, var output]:
            ExtractShapeMap(input, output);
            break;
        case ["pack", var basePack, var tsv, var result]:
            ExtendPack(basePack, tsv, result);
            break;
        case ["strings", var originalAssembly]:
            GamePatch.WriteStringInventory(originalAssembly, Console.Out);
            break;
        case ["ui-template", var templateAssembly]:
            WriteUiTemplate(Console.Out, GamePatch.VerifyUiSites(templateAssembly));
            break;
        case ["check-bindings", var bindingsAssembly]:
            GamePatch.VerifyBindings(bindingsAssembly);
            Console.WriteLine("Verified history, choice, language selection and UI bindings in memory.");
            break;
        default:
            Console.Error.WriteLine("patch <original Assembly-CSharp.dll> <new output directory>");
            Console.Error.WriteLine("patch-tmp <original Unity.TextMeshPro.dll> <Thrust.ScriptLayout.dll> <new output DLL>");
            Console.Error.WriteLine("patch-interface <supported localized Assembly-CSharp.dll> <Thrust.ScriptLayout.dll> <new output DLL>");
            Console.Error.WriteLine("extract-shape-map <Thrust.ScriptLayout.dll> <new output map>");
            Console.Error.WriteLine("pack <base LangPack.zip> <edited translations.tsv> <new output.zip>");
            Console.Error.WriteLine("strings <original Assembly-CSharp.dll>");
            Console.Error.WriteLine("ui-template <original Assembly-CSharp.dll>");
            Console.Error.WriteLine("check-bindings <original Assembly-CSharp.dll>");
            return 2;
    }
    return 0;
}
catch (Exception error)
{
    Console.Error.WriteLine(error.Message);
    return 1;
}

static void ExtractShapeMap(string input, string output)
{
    using var module = ModuleDefinition.ReadModule(input);
    if (module.Assembly.Name.Name != "Thrust.ScriptLayout")
        throw new InvalidDataException("Expected the Thrust script layout assembly.");
    var map = module.Resources.OfType<EmbeddedResource>().Single(resource => resource.Name == "shape-map.bin");
    using var source = map.GetResourceStream();
    using var target = new FileStream(output, FileMode.CreateNew);
    source.CopyTo(target);
}

static void BuildPatch(string original, string output)
{
    output = Path.GetFullPath(output);
    if (Path.Exists(output))
        throw new IOException($"Output already exists: {output}");

    var staging = output + ".tmp-" + Guid.NewGuid().ToString("N");
    Directory.CreateDirectory(staging);
    try
    {
        string version = GamePatch.WritePatchedAssembly(original, Path.Combine(staging, "Assembly-CSharp.dll"));
        var sites = GamePatch.SitesFor(version);
        var runtime = typeof(ExtraText).Assembly.Location;
        File.Copy(runtime, Path.Combine(staging, Path.GetFileName(runtime)));
        using (var tsv = File.CreateText(Path.Combine(staging, "ui-template.tsv")))
            WriteUiTemplate(tsv, sites);
        Directory.Move(staging, output);
        Console.WriteLine($"Patched {version} DLL and runtime; {sites.Length} UI sites: {output}");
    }
    finally
    {
        if (Directory.Exists(staging))
            Directory.Delete(staging, recursive: true);
    }
}

static void WriteUiTemplate(TextWriter output, GamePatch.UiSite[] sites)
{
    output.WriteLine("# kind\tkey\toriginal\ttranslation");
    foreach (var site in sites)
    {
        output.WriteLine($"ui\t{site.Key}\t{Escape(site.Source)}\t");
        if (site.SerializedSource is not null)
            output.WriteLine($"ui\t{site.Key}\t{Escape(site.SerializedSource)}\t");
    }
}

static void ExtendPack(string basePack, string tsv, string output)
{
    if (Path.Exists(output))
        throw new IOException($"Output already exists: {output}");
    using var input = File.OpenRead(tsv);
    if (input.Length > ExtraText.MaxEntryBytes)
        throw new InvalidDataException("TSV file is too large.");
    var strictUtf8 = new UTF8Encoding(false, true);
    using (var reader = new StreamReader(input, strictUtf8, detectEncodingFromByteOrderMarks: true, leaveOpen: true))
        ExtraText.Validate(reader);
    input.Position = 0;

    using var source = ZipFile.OpenRead(basePack);
    if (source.Entries.Count(entry => entry.Name == "manifest.txt") != 1
        || source.GetEntry("manifest.txt") is not { } manifest)
        throw new InvalidDataException("The base LangPack must contain one manifest.txt.");
    if (source.Entries.Any(entry => entry.FullName is ExtraText.EntryName or ExtraText.EntryName083d or ExtraText.EntryNameSteamDemo))
        throw new InvalidDataException("The base LangPack already contains an extension. Use the original ZIP.");
    using var manifestText = new StreamReader(manifest.Open(), strictUtf8);
    var versions = manifestText.ReadToEnd().Split('\n').Select(line => line.TrimEnd('\r'))
        .Where(line => line.StartsWith("game_version=", StringComparison.Ordinal)).ToArray();
    string entryName = versions switch
    {
        [] or ["game_version=0.8.3"] => ExtraText.EntryName,
        ["game_version=0.8.3d"] => ExtraText.EntryName083d,
        ["game_version=" + GamePatch.SteamDemoVersion] => ExtraText.EntryNameSteamDemo,
        _ => throw new InvalidDataException("Unsupported or ambiguous LangPack game version.")
    };

    var staging = output + ".tmp-" + Guid.NewGuid().ToString("N");
    try
    {
        using (var destination = ZipFile.Open(staging, ZipArchiveMode.Create))
        {
            foreach (var entry in source.Entries)
            {
                using var from = entry.Open();
                var copy = destination.CreateEntry(entry.FullName);
                copy.LastWriteTime = entry.LastWriteTime;
                using var to = copy.Open();
                from.CopyTo(to);
            }
            var extensionEntry = destination.CreateEntry(entryName);
            extensionEntry.LastWriteTime = new DateTimeOffset(1980, 1, 1, 0, 0, 0, TimeSpan.Zero);
            using var extension = extensionEntry.Open();
            input.CopyTo(extension);
        }
        File.Move(staging, output);
        Console.WriteLine($"Extended LangPack: {output}");
    }
    finally
    {
        File.Delete(staging);
    }
}

static string Escape(string text) => text.Replace("\\", "\\\\").Replace("\r", "\\r").Replace("\n", "\\n").Replace("\t", "\\t");
