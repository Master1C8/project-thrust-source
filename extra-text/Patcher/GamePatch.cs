using System.Security.Cryptography;
using System.Text.Json;
using Mono.Cecil;
using Mono.Cecil.Cil;
using Mono.Cecil.Rocks;
using Thrust.ExtraText;

internal static partial class GamePatch
{
    private const string SupportedHash = "0FBF556067E9A731FD9CFED59E8BCABEAAAB16D96646D297E18E7684A687FA8A";
    private const string SupportedHash083d = "A54C9921E39E54A9B93D19367D1C5D11E625106FCF5E6A417B1235CBE9C4525F";
    private const string SteamDemoHash = "C812AAFFA646F39C4B57512C7550DED95BBAECB45CEBDF822514C2B80CCF6C9C";
    internal const string SteamDemoVersion = "0.8.1";
    private const string RuntimeType = "Thrust.ExtraText.ExtraText";

    internal sealed record UiSite(string Type, string Method, string Key, string Source,
                                  string? Field = null, string? SerializedSource = null);

    internal static readonly UiSite[] Sites =
    [
        new("GeneRepairMinigame", "UpdateStrings", "gene.remaining-pairs", "Remaining Pairs: "),
        new("GeneRepairMinigame", "UpdateStrings", "gene.required-stability", "Required Stability: "),
        new("GeneRepairMinigame", "UpdateStrings", "gene.sequence-stability", "Sequence Stability: "),
        new("GeneRepairMinigame/<CompleteMinigame>d__50", "MoveNext", "gene.bypassed", "Bypassed", "autoWinText", "Success?"),
        new("GeneRepairMinigame/<CompleteMinigame>d__50", "MoveNext", "gene.success", "Success!"),
        new("GeneRepairMinigame/<CompleteMinigame>d__50", "MoveNext", "gene.failed", "Failed"),
        new("NameInputPrompt", "OnConfirm", "name.too-long", "Name too long!"),
        new("ContactsManager", "OnContactClicked", "contact.height", "{0} cm / {1}' {2}\""),
        new("ContactsManager", "OnContactClicked", "contact.weight", "{0} kg / {1} lbs"),
        new("SaveSlotUI", "SetAsNewSave", "save.new", "New Save"),
        new("SaveSlotUI/<>c__DisplayClass7_0", "<SetSlot>b__0", "save.overwrite-prefix", "Overwrite Save:\n"),
        new("SaveSlotUI/<>c__DisplayClass7_0", "<SetSlot>b__1", "save.load-prefix", "Load Save:\n"),
        new("SaveSlotUI/<>c__DisplayClass7_0", "<SetSlot>b__1", "save.load-suffix", "?\nUnsaved progress will be lost."),
        new("SaveSystem", "SaveToFile", "save.notice-saved-prefix", "Saved to "),
        new("SaveSystem", "LoadFromFile", "save.notice-loaded-prefix", "Loaded from "),
        new("GalleryController", "UpdatePageText", "gallery.page", "Page {0} of {1}"),
        new("GalleryController", "UpdateUnlockText", "gallery.unlocked", "{0} of {1} Unlocked"),
        new("GalleryController", "ShowPage", "gallery.unlocks-version", "Unlocks in v"),
        new("CardioMinigame", "Start", "cardio.target", "Target: {0}"),
        new("CardioMinigame", "UpdateUI", "cardio.steps-per-minute", "Steps/Min: {0}"),
        new("SpokenLogController", "GenerateSpokenLog", "log.you", "You"),
        new("TimeOfDayIconUI", "UpdateTimeText", "clock.am", "AM"),
        new("TimeOfDayIconUI", "UpdateTimeText", "clock.pm", "PM"),
        new("TimeOfDayIconUI", "UpdateTimeText", "clock.day-prefix", "Day {0}, "),
        new("LanguageSelectUI", "HandleVersionMismatch", "language.version-warning-start",
            "Warning: This language pack was made for version "),
        new("LanguageSelectUI", "HandleVersionMismatch", "language.version-warning-current", ".\nCurrent version is "),
        new("LanguageSelectUI", "HandleVersionMismatch", "language.version-warning-end", ". Some text may not be translated."),
    ];

    private sealed record DisplaySite(string Type, string Method, int Offset, string Field, string Key);

    private static readonly DisplaySite[] Display083d =
    [
        new("DialogueUI", "ShowNode", 0x024a, "DialogueNode::dialogueText", "node.body"),
        new("DialogueUI", "ShowNode", 0x0321, "DialogueNode::dialogueText", "node.body"),
        new("DialogueRestorer", "RestoreSnapshot", 0x01be, "DialogueNode::dialogueText", "node.body"),
        new("SpokenLogController", "GenerateSpokenLog", 0x0119, "DialogueNode::dialogueText", "node.body"),
        new("DialogueUI", "GetSpeakerDisplayName", 0x0036, "DialogueNode::speakerName", "node.speaker"),
        new("SpokenLogController", "GenerateSpokenLog", 0x0095, "DialogueNode::speakerName", "node.speaker"),
        new("DialogueUI", "GetSpeakerDisplayName", 0x0022, "CharacterData::displayName", "character.displayName"),
        new("SpokenLogController", "GenerateSpokenLog", 0x00aa, "CharacterData::displayName", "character.displayName"),
        new("ContactsManager", "Populate", 0x0087, "CharacterData::displayName", "character.displayName"),
        new("ContactsManager", "OnContactClicked", 0x0109, "CharacterData::race", "character.race"),
        new("ContactsManager", "OnContactClicked", 0x01b3, "CharacterData::fullname", "character.fullname"),
    ];

    private static readonly DisplaySite[] DisplaySteamDemo = Display083d.Select(site => site switch
    {
        { Type: "DialogueUI", Method: "ShowNode", Offset: 0x024a } => site with { Offset = 0x0239 },
        { Type: "DialogueUI", Method: "ShowNode", Offset: 0x0321 } => site with { Offset = 0x0310 },
        { Type: "DialogueRestorer", Method: "RestoreSnapshot" } => site with { Offset = 0x00b4 },
        { Type: "ContactsManager", Offset: 0x0109 } => site with { Offset = 0x014f },
        { Type: "ContactsManager", Offset: 0x01b3 } => site with { Offset = 0x01f9 },
        _ => site
    }).ToArray();

    private static DisplaySite[] DisplaysFor(string version) => version switch
    {
        "0.8.3d" => Display083d,
        SteamDemoVersion => DisplaySteamDemo,
        _ => []
    };

    internal static UiSite[] SitesFor(string version) => version == SteamDemoVersion
        ? Sites.Where(site => site.Key != "gene.bypassed")
            .Select(site => site.Type == "GeneRepairMinigame/<CompleteMinigame>d__50"
                ? site with { Type = "GeneRepairMinigame/<CompleteMinigame>d__46" }
                : site).ToArray()
        : Sites;

    private static (byte[] Bytes, string Version) ReadSupportedAssembly(string originalPath)
    {
        byte[] bytes = File.ReadAllBytes(originalPath);
        string version = Convert.ToHexString(SHA256.HashData(bytes)) switch
        {
            SupportedHash => "0.8.3",
            SupportedHash083d => "0.8.3d",
            SteamDemoHash => SteamDemoVersion,
            _ => throw new InvalidDataException("Expected a supported unmodified Windows Assembly-CSharp.dll.")
        };
        return (bytes, version);
    }

    internal static void WriteStringInventory(string originalPath, TextWriter output)
    {
        using var input = new MemoryStream(ReadSupportedAssembly(originalPath).Bytes);
        using var assembly = AssemblyDefinition.ReadAssembly(input);
        var methods = assembly.MainModule.GetTypes().SelectMany(type => type.Methods);
        foreach (var method in methods.Where(method => method.HasBody))
        {
            foreach (var instruction in method.Body.Instructions.Where(instruction => instruction.OpCode == OpCodes.Ldstr))
            {
                output.WriteLine(JsonSerializer.Serialize(new
                {
                    method = method.FullName,
                    offset = instruction.Offset,
                    source = (string)instruction.Operand,
                    nextOpcode = instruction.Next?.OpCode.Name,
                    adjacentMethod = (instruction.Next?.Operand as MethodReference)?.FullName,
                }));
            }
        }
    }

    internal static UiSite[] VerifyUiSites(string originalPath)
    {
        var (bytes, version) = ReadSupportedAssembly(originalPath);
        using var input = new MemoryStream(bytes);
        using var assembly = AssemblyDefinition.ReadAssembly(input);
        var sites = SitesFor(version);
        foreach (var site in sites)
        {
            var method = Method(assembly.MainModule.GetType(site.Type), site.Method);
            FindUiInstruction(method, site);
        }
        return sites;
    }

    internal static void VerifyBindings(string originalPath)
    {
        var (bytes, version) = ReadSupportedAssembly(originalPath);
        using var input = new MemoryStream(bytes);
        using var assembly = AssemblyDefinition.ReadAssembly(input);
        Rewrite(assembly.MainModule, version);
        VerifyPatchedModule(assembly.MainModule, version);
    }

    internal static string WritePatchedAssembly(string originalPath, string outputPath)
    {
        var (bytes, version) = ReadSupportedAssembly(originalPath);

        using var resolver = new DefaultAssemblyResolver();
        resolver.AddSearchDirectory(Path.GetDirectoryName(Path.GetFullPath(originalPath))!);
        using var input = new MemoryStream(bytes);
        using var assembly = AssemblyDefinition.ReadAssembly(input, new ReaderParameters { AssemblyResolver = resolver });
        Rewrite(assembly.MainModule, version);
        assembly.Write(outputPath);
        using var written = AssemblyDefinition.ReadAssembly(outputPath);
        VerifyPatchedModule(written.MainModule, version);
        return version;
    }

    private static string LoadHook(string version) => version switch
    {
        "0.8.3d" => nameof(ExtraText.LoadResult083d),
        SteamDemoVersion => nameof(ExtraText.LoadSteamDemo),
        _ => nameof(ExtraText.LoadResult)
    };

    private static void Rewrite(ModuleDefinition module, string version)
    {
        using var runtime = AssemblyDefinition.ReadAssembly(typeof(ExtraText).Assembly.Location);
        var runtimeType = runtime.MainModule.GetType(RuntimeType);
        MethodReference Import(string name) => module.ImportReference(Method(runtimeType, name));
        var displays = DisplaysFor(version);
        var displayAnchors = displays.Select(site =>
        {
            var method = Method(module.GetType(site.Type), site.Method);
            var anchor = method.Body.Instructions.Single(i => i.Offset == site.Offset && i.OpCode == OpCodes.Ldfld
                && i.Operand is FieldReference f && f.FullName == "System.String " + site.Field);
            return (site, method, anchor);
        }).ToArray();

        PatchChoice(module, Import(nameof(ExtraText.Choice)), version);
        PatchHistory(module, Import(nameof(ExtraText.History)));
        PatchLanguageSelection(module, Import(nameof(ExtraText.Reset)), Import(LoadHook(version)));
        PatchUi(module, Import(nameof(ExtraText.Ui)), SitesFor(version));
        if (version == SteamDemoVersion)
        {
            DemoProfileLiteral(module, "LocalizationManager", "get_LanguageFolder", "Languages").Operand = @"Languages\VNRevival Steam Demo";
            DemoProfileLiteral(module, "PersistentSaveSystem", ".cctor", "persistent.json").Operand = "persistent-steam-demo.json";
            PatchDemoGallery(module);
            PatchDemoClock(module, Import(nameof(ExtraText.SetDemoClockOptions)));
        }
        if (displayAnchors.Length > 0)
        {
            PatchWeekday(module, Import(nameof(ExtraText.Weekday)));
            PatchEastAsianWrap(module, Import(nameof(ExtraText.WrapEastAsian)));
            var hook = Import(nameof(ExtraText.DisplayField));
            foreach (var (site, method, anchor) in displayAnchors)
            {
                var field = (FieldReference)anchor.Operand;
                var il = method.Body.GetILProcessor();
                method.Body.SimplifyMacros();
                // Keep incoming branches aimed at the start of the replacement sequence.
                anchor.OpCode = OpCodes.Dup;
                anchor.Operand = null;
                InsertAfter(il, anchor, il.Create(OpCodes.Ldfld, field),
                    il.Create(OpCodes.Ldstr, site.Key), il.Create(OpCodes.Call, hook));
                method.Body.OptimizeMacros();
            }
        }
    }

    private static Instruction DemoProfileLiteral(ModuleDefinition module, string type, string method, string value) =>
        Method(module.GetType(type), method).Body.Instructions.Single(instruction =>
            instruction.OpCode == OpCodes.Ldstr && (string)instruction.Operand == value);

    private static void PatchWeekday(ModuleDefinition module, MethodReference weekday)
    {
        var clock = Method(module.GetType("TimeOfDayIconUI"), "UpdateTimeText");
        var anchor = clock.Body.Instructions.Single(i => i.OpCode == OpCodes.Box &&
            i.Operand is TypeReference type && type.FullName == "GameDay");
        clock.Body.SimplifyMacros();
        var il = clock.Body.GetILProcessor();
        anchor.OpCode = OpCodes.Nop;
        anchor.Operand = null;
        InsertAfter(il, anchor, LocaleInstructions(module, il).Append(il.Create(OpCodes.Call, weekday)).ToArray());
        clock.Body.OptimizeMacros();
    }

    private static Instruction[] LocaleInstructions(ModuleDefinition module, ILProcessor il)
    {
        var manager = module.GetType("LocalizationManager");
        var getCode = il.Create(OpCodes.Callvirt, Method(manager, "get_CurrentLanguageCode"));
        var ready = il.Create(OpCodes.Nop);
        return
        [
            il.Create(OpCodes.Call, Method(manager, "get_Instance")),
            il.Create(OpCodes.Dup),
            il.Create(OpCodes.Brtrue, getCode),
            il.Create(OpCodes.Pop),
            il.Create(OpCodes.Ldnull),
            il.Create(OpCodes.Br, ready),
            getCode,
            ready,
        ];
    }

    private static void PatchEastAsianWrap(ModuleDefinition module, MethodReference wrapHook)
    {
        var dialogue = module.GetType("DialogueUI");
        var wrap = Method(dialogue, "WrapText");
        var body = dialogue.Fields.Single(f => f.Name == "dialogueBodyText");
        var paginate = Method(dialogue, "PaginateText");
        var call = paginate.Body.Instructions.Single(i => i.Operand is MethodReference m && m.FullName == wrap.FullName);
        if (call.Previous.Previous.Operand is not FieldReference field || field.FullName != body.FullName)
            throw new InvalidDataException("Unexpected dialogue wrapping component.");
        var preferred = (MethodReference)wrap.Body.Instructions.Single(i =>
            i.Operand is MethodReference m && m.Name == "GetPreferredValues" && m.Parameters.Count == 3).Operand;
        var horizontal = (FieldReference)wrap.Body.Instructions.Single(i =>
            i.Operand is FieldReference f && f.FullName == "System.Single UnityEngine.Vector2::x").Operand;

        var measure = new MethodDefinition("MeasureUnwrappedDialogue", MethodAttributes.Private |
            MethodAttributes.HideBySig, module.TypeSystem.Single);
        measure.Parameters.Add(new ParameterDefinition(module.TypeSystem.String));
        dialogue.Methods.Add(measure);
        var measureIl = measure.Body.GetILProcessor();
        measureIl.Emit(OpCodes.Ldarg_0);
        measureIl.Emit(OpCodes.Ldfld, body);
        measureIl.Emit(OpCodes.Ldarg_1);
        measureIl.Emit(OpCodes.Ldc_R4, float.PositiveInfinity);
        measureIl.Emit(OpCodes.Ldc_R4, float.PositiveInfinity);
        measureIl.Emit(OpCodes.Callvirt, preferred);
        measureIl.Emit(OpCodes.Ldfld, horizontal);
        measureIl.Emit(OpCodes.Ret);

        var constructor = new MethodReference(".ctor", module.TypeSystem.Void, wrapHook.Parameters[1].ParameterType)
        {
            HasThis = true,
        };
        constructor.Parameters.Add(new ParameterDefinition(module.TypeSystem.Object));
        constructor.Parameters.Add(new ParameterDefinition(module.TypeSystem.IntPtr));
        wrap.Body.SimplifyMacros();
        var il = wrap.Body.GetILProcessor();
        var original = wrap.Body.Instructions.First();
        var fallback = il.Create(OpCodes.Pop);
        foreach (var instruction in new[]
        {
            il.Create(OpCodes.Ldarg_1),
            il.Create(OpCodes.Ldarg_0),
            il.Create(OpCodes.Ldftn, measure),
            il.Create(OpCodes.Newobj, constructor),
            il.Create(OpCodes.Ldarg_3),
        }.Concat(LocaleInstructions(module, il)).Concat(new[]
        {
            il.Create(OpCodes.Call, wrapHook),
            il.Create(OpCodes.Dup),
            il.Create(OpCodes.Brfalse, fallback),
            il.Create(OpCodes.Ret),
            fallback,
        }))
            il.InsertBefore(original, instruction);
        wrap.Body.OptimizeMacros();
    }

    private static void PatchChoice(ModuleDefinition module, MethodReference hook, string version)
    {
        var method = Method(module.GetType("DialogueUI"), "ShowChoices");
        var node = module.GetType("DialogueNode");
        var choice = module.GetType("DialogueChoice");
        var closureName = version == SteamDemoVersion ? "<>c__DisplayClass48_0" : "<>c__DisplayClass49_0";
        var closureChoice = method.DeclaringType.NestedTypes.Single(type => type.Name == closureName)
            .Fields.Single(field => field.Name == "choice");
        var closureLocal = method.Body.Variables.Single(local => local.VariableType.FullName == closureChoice.DeclaringType.FullName);
        var choiceList = node.Fields.Single(field => field.Name == "choices");
        var choiceText = choice.Fields.Single(field => field.Name == "choiceText");
        var nodeId = node.Fields.Single(field => field.Name == "id");
        var setter = method.Body.Instructions.Single(i =>
            i.Operand is MethodReference called && called.DeclaringType.FullName == "TMPro.TMP_Text" && called.Name == "set_text");
        var nameGetter = method.Body.Instructions
            .Select(i => i.Operand).OfType<MethodReference>()
            .First(called => called.DeclaringType.FullName == "UnityEngine.Object" && called.Name == "get_name");
        var listInterface = new TypeReference("System.Collections", "IList", module, module.TypeSystem.Object.Scope);
        var indexOf = new MethodReference("IndexOf", module.TypeSystem.Int32, listInterface) { HasThis = true };
        indexOf.Parameters.Add(new ParameterDefinition(module.TypeSystem.Object));

        method.Body.SimplifyMacros();
        var il = method.Body.GetILProcessor();
        // Stack already contains the TMP receiver and text after the native fallback.
        InsertAfter(il, setter.Previous,
            il.Create(OpCodes.Ldarg_1), il.Create(OpCodes.Ldfld, nodeId),
            il.Create(OpCodes.Ldarg_1), il.Create(OpCodes.Callvirt, nameGetter),
            il.Create(OpCodes.Ldarg_1), il.Create(OpCodes.Ldfld, choiceList),
            il.Create(OpCodes.Ldloc, closureLocal), il.Create(OpCodes.Ldfld, closureChoice),
            il.Create(OpCodes.Callvirt, indexOf),
            il.Create(OpCodes.Ldloc, closureLocal), il.Create(OpCodes.Ldfld, closureChoice),
            il.Create(OpCodes.Ldfld, choiceText), il.Create(OpCodes.Call, hook));
        method.Body.OptimizeMacros();
    }

    private static void PatchLanguageSelection(ModuleDefinition module, MethodReference reset, MethodReference loadResult)
    {
        var manager = module.GetType("LocalizationManager");
        var load = Method(manager, "LoadPack");
        var unload = Method(manager, "UnloadPack");
        foreach (var method in new[] { load, unload })
        {
            method.Body.SimplifyMacros();
            var il = method.Body.GetILProcessor();
            il.InsertBefore(method.Body.Instructions[0], il.Create(OpCodes.Call, reset));
        }
        var loadIl = load.Body.GetILProcessor();
        foreach (var exit in load.Body.Instructions.Where(i => i.OpCode == OpCodes.Ret).ToArray())
        {
            // Reuse the exit so existing branches to it also run the hook.
            exit.OpCode = OpCodes.Dup;
            InsertAfter(loadIl, exit, loadIl.Create(OpCodes.Ldarg_1), loadIl.Create(OpCodes.Call, loadResult), loadIl.Create(OpCodes.Ret));
        }
        load.Body.OptimizeMacros();
        unload.Body.OptimizeMacros();
    }

    private static void PatchHistory(ModuleDefinition module, MethodReference hook)
    {
        var method = Method(module.GetType("SpokenLogController"), "GenerateSpokenLog");
        var rawHistory = method.Body.Instructions.Single(i => i.Offset == 0x0119
            && i.Operand is FieldReference field && field.FullName == "System.String DialogueNode::dialogueText");
        var node = module.GetType("DialogueNode");
        var showSpeaker = node.Fields.Single(field => field.Name == "showSpeakerName");
        var manager = module.GetType("LocalizationManager");
        var getManager = Method(manager, "get_Instance");
        var getLine = Method(manager, "GetLine");
        var getName = Method(module.GetType("DialogueUI"), "ShowChoices").Body.Instructions
            .Select(i => i.Operand).OfType<MethodReference>()
            .First(called => called.DeclaringType.FullName == "UnityEngine.Object" && called.Name == "get_name");
        var unityEquals = method.Body.Instructions.Select(i => i.Operand).OfType<MethodReference>()
            .First(called => called.DeclaringType.FullName == "UnityEngine.Object" && called.Name == "op_Equality");
        var getLineDelegate = new MethodReference(".ctor", module.TypeSystem.Void, hook.Parameters[1].ParameterType)
        {
            HasThis = true,
        };
        getLineDelegate.Parameters.Add(new ParameterDefinition(module.TypeSystem.Object));
        getLineDelegate.Parameters.Add(new ParameterDefinition(module.TypeSystem.IntPtr));

        var continuation = rawHistory.Next;
        method.Body.SimplifyMacros();
        if (rawHistory.Previous.Operand is not VariableDefinition nodeLocal
            || nodeLocal.VariableType.FullName != node.FullName)
            throw new InvalidDataException("Expected the historical dialogue node on the evaluation stack.");
        var il = method.Body.GetILProcessor();
        var skipLookup = il.Create(OpCodes.Pop);
        InsertAfter(il, rawHistory,
            il.Create(OpCodes.Call, getManager),
            il.Create(OpCodes.Dup), il.Create(OpCodes.Ldnull), il.Create(OpCodes.Call, unityEquals),
            il.Create(OpCodes.Brtrue, skipLookup),
            il.Create(OpCodes.Ldftn, getLine), il.Create(OpCodes.Newobj, getLineDelegate),
            il.Create(OpCodes.Ldloc, nodeLocal), il.Create(OpCodes.Callvirt, getName),
            il.Create(OpCodes.Ldloc, nodeLocal), il.Create(OpCodes.Ldfld, showSpeaker),
            il.Create(OpCodes.Call, hook), il.Create(OpCodes.Br, continuation), skipLookup);
        method.Body.OptimizeMacros();
    }

    private static void PatchUi(ModuleDefinition module, MethodReference hook, UiSite[] sites)
    {
        foreach (var group in sites.GroupBy(site => (site.Type, site.Method)))
        {
            var method = Method(module.GetType(group.Key.Type), group.Key.Method);
            method.Body.SimplifyMacros();
            var il = method.Body.GetILProcessor();
            foreach (var site in group)
            {
                var original = FindUiInstruction(method, site);
                InsertAfter(il, original, il.Create(OpCodes.Ldstr, site.Key), il.Create(OpCodes.Call, hook));
            }
            method.Body.OptimizeMacros();
        }
    }

    private static Instruction FindUiInstruction(MethodDefinition method, UiSite site)
    {
        var sites = method.Body.Instructions.Where(i => site.Field == null
            ? i.OpCode == OpCodes.Ldstr && (string)i.Operand == site.Source
            : i.OpCode == OpCodes.Ldfld && i.Operand is FieldReference field
               && field.Name == site.Field && field.FieldType.FullName == "System.String").ToArray();
        if (sites.Length != 1)
            throw new InvalidDataException($"Expected one source binding for {site.Key}; found {sites.Length}.");
        return sites[0];
    }

    private static void VerifyPatchedModule(ModuleDefinition module, string version)
    {
        RequireCall(Method(module.GetType("DialogueUI"), "ShowChoices"), nameof(ExtraText.Choice), 1);
        RequireCall(Method(module.GetType("SpokenLogController"), "GenerateSpokenLog"), nameof(ExtraText.History), 1);
        var manager = module.GetType("LocalizationManager");
        RequireCall(Method(manager, "LoadPack"), nameof(ExtraText.Reset), 1);
        RequireCall(Method(manager, "LoadPack"), LoadHook(version), 2);
        RequireCall(Method(manager, "UnloadPack"), nameof(ExtraText.Reset), 1);
        var displays = DisplaysFor(version);
        if (displays.Length > 0)
        {
            RequireCall(Method(module.GetType("TimeOfDayIconUI"), "UpdateTimeText"), nameof(ExtraText.Weekday), 1);
            RequireCall(Method(module.GetType("DialogueUI"), "WrapText"), nameof(ExtraText.WrapEastAsian), 1);
            foreach (var group in displays.GroupBy(site => (site.Type, site.Method)))
                RequireCall(Method(module.GetType(group.Key.Type), group.Key.Method),
                    nameof(ExtraText.DisplayField), group.Count());
        }
        if (version == SteamDemoVersion)
        {
            DemoProfileLiteral(module, "LocalizationManager", "get_LanguageFolder", @"Languages\VNRevival Steam Demo");
            DemoProfileLiteral(module, "PersistentSaveSystem", ".cctor", "persistent-steam-demo.json");
            VerifyDemoDisplay(module);
        }
        foreach (var group in SitesFor(version).GroupBy(site => (site.Type, site.Method)))
        {
            var method = Method(module.GetType(group.Key.Type), group.Key.Method);
            RequireCall(method, nameof(ExtraText.Ui), group.Count());
            foreach (var site in group)
            {
                var instruction = method.Body.Instructions.Single(i => i.OpCode == OpCodes.Ldstr && (string)i.Operand == site.Key);
                if (instruction.Next.Operand is not MethodReference call || call.DeclaringType.FullName != RuntimeType
                    || call.Name != nameof(ExtraText.Ui))
                    throw new InvalidDataException($"Missing UI hook at {site.Key}.");
            }
        }
    }

    private static void RequireCall(MethodDefinition method, string hook, int count)
    {
        if (method.Body.Instructions.Count(i => i.OpCode == OpCodes.Call && i.Operand is MethodReference call
            && call.DeclaringType.FullName == RuntimeType && call.Name == hook) != count)
            throw new InvalidDataException($"Incorrect hook count in {method.FullName}.");
    }

    private static MethodDefinition Method(TypeDefinition type, string name) => type.Methods.Single(m => m.Name == name);

    private static void InsertAfter(ILProcessor il, Instruction anchor, params Instruction[] instructions)
    {
        foreach (var instruction in instructions)
        {
            il.InsertAfter(anchor, instruction);
            anchor = instruction;
        }
    }
}
