using System.Security.Cryptography;
using Mono.Cecil;
using Mono.Cecil.Cil;
using Mono.Cecil.Rocks;

internal static class InterfacePatch
{
    private static readonly HashSet<string> Supported = new(StringComparer.OrdinalIgnoreCase)
    {
        "bb8d4679a8376dbf3816327b856ff4ea52b22717ef79ca8aef7701286dfb7248",
        "096fc0958cca424bf9fdcba8f6806eb4072b5320d9062349f7e570cb4b6d44c1",
    };

    private static readonly HashSet<string> PreviousInterfaces = new(StringComparer.OrdinalIgnoreCase)
    {
        "36ece0776087fc743f61dfe7e9a05a70d929ad781d71565470913da25acbe0e0",
        "1d8c6eee9ed00c8fd958465c132e80cb86797b7ff6eaf229a43ad2c67b57faff",
    };

    internal static void Write(string original, string layout, string output)
    {
        var bytes = File.ReadAllBytes(original);
        string digest = Convert.ToHexString(SHA256.HashData(bytes));
        bool keepExisting = PreviousInterfaces.Contains(digest);
        if (!keepExisting && !Supported.Contains(digest))
            throw new InvalidDataException("Expected an approved Private 0.8.3d or Steam Demo localization assembly.");
        if (Path.Exists(output)) throw new IOException($"Output already exists: {output}");

        using var game = ModuleDefinition.ReadModule(new MemoryStream(bytes));
        using var runtime = ModuleDefinition.ReadModule(layout);
        var surface = runtime.GetType("Thrust.ScriptLayout.InterfaceLayout")
            ?? throw new InvalidDataException("The interface layout module is missing.");
        MethodReference Hook(string name) => game.ImportReference(Method(surface, name));
        var manager = game.GetType("LocalizationManager");
        var locale = Method(manager, "get_CurrentLanguageCode");
        var managerInstance = Method(manager, "get_Instance");
        var contact = Hook("Contact");
        var controller = game.GetType("ContactViewController");
        var log = Hook("History");
        var logController = game.GetType("SpokenLogController");
        var slot = game.GetType("SaveSlotUI");
        var newSave = Hook("NewSave");
        var existingSave = Hook("ExistingSave");
        var menus = Hook("Menus");
        var getUi = Method(manager, "GetUI");
        var lookup = new MethodReference(".ctor", game.TypeSystem.Void, menus.Parameters[0].ParameterType)
        {
            HasThis = true,
        };
        lookup.Parameters.Add(new ParameterDefinition(game.TypeSystem.Object));
        lookup.Parameters.Add(new ParameterDefinition(game.TypeSystem.IntPtr));

        List<(string Type, string Method, string Hook, int Exits)> patched = [];
        if (!keepExisting) patched.AddRange(new[]
        {
            Exit(game.GetType("ContactsManager"), "OnContactClicked", contact, il =>
            [
                il.Create(OpCodes.Ldsfld, Field(controller, "instance")),
                il.Create(OpCodes.Call, managerInstance),
                il.Create(OpCodes.Callvirt, locale),
            ]),
            Exit(logController, "Toggle", log, il =>
            [
                il.Create(OpCodes.Ldarg_0),
                il.Create(OpCodes.Ldfld, Field(logController, "logTextBG")),
            ]),
            Exit(slot, "SetAsNewSave", newSave, il =>
            [
                il.Create(OpCodes.Ldarg_0),
                il.Create(OpCodes.Ldfld, Field(slot, "labelText")),
                il.Create(OpCodes.Ldarg_0),
                il.Create(OpCodes.Ldfld, Field(slot, "slotButton")),
                il.Create(OpCodes.Ldarg_0),
                il.Create(OpCodes.Ldfld, Field(slot, "screenshotImage")),
            ]),
            Exit(slot, "SetSlot", existingSave, il =>
            [
                il.Create(OpCodes.Ldarg_0),
                il.Create(OpCodes.Ldfld, Field(slot, "labelText")),
            ]),
            Exit(manager, "ApplyUITranslations", menus, il =>
            [
                il.Create(OpCodes.Ldarg_0),
                il.Create(OpCodes.Ldftn, getUi),
                il.Create(OpCodes.Newobj, lookup),
                il.Create(OpCodes.Ldarg_0),
                il.Create(OpCodes.Call, locale),
            ]),
            Exit(manager, "RevertUITranslations", menus, il =>
            [
                il.Create(OpCodes.Ldnull),
                il.Create(OpCodes.Ldnull),
            ]),
        });

        Instruction[] Locale(ILProcessor il) =>
            [il.Create(OpCodes.Call, managerInstance), il.Create(OpCodes.Callvirt, locale)];
        Instruction[] Translation(ILProcessor il) =>
        [
            il.Create(OpCodes.Call, managerInstance),
            il.Create(OpCodes.Ldftn, getUi),
            il.Create(OpCodes.Newobj, lookup),
        ];
        var saveCaption = Hook("SaveCaption");
        var confirmation = game.GetType("ConfirmationPopup");
        var notifier = game.GetType("SaveLoadNotifier");
        patched.AddRange(new[]
        {
            Exit(slot, "SetSlot", saveCaption, il =>
                [il.Create(OpCodes.Ldarg_0), il.Create(OpCodes.Ldfld, Field(slot, "labelText")), ..Locale(il)]),
            Exit(notifier, "UpdateText", Hook("SaveNotice"), il =>
                [il.Create(OpCodes.Ldarg_0), il.Create(OpCodes.Ldfld, Field(notifier, "text")), ..Locale(il)]),
            Exit(confirmation, "Show", Hook("Confirmation"), il =>
            [
                il.Create(OpCodes.Ldarg_0), il.Create(OpCodes.Ldfld, Field(confirmation, "promptText")),
                il.Create(OpCodes.Ldarg_0), il.Create(OpCodes.Ldfld, Field(confirmation, "confirmButton")),
                il.Create(OpCodes.Ldarg_0), il.Create(OpCodes.Ldfld, Field(confirmation, "cancelButton")),
                ..Locale(il),
            ]),
            Exit(game.GetType("MinigameController"), "OnSceneLoaded", Hook("RussianMinigame"), il =>
                [il.Create(OpCodes.Ldarg_1), ..Translation(il), ..Locale(il)]),
        });
        var languagePicker = Method(game.GetType("LanguageSelectUI"), "Populate");
        TranslateLiteral(languagePicker, "English (Default)", managerInstance, getUi);

        var phone = game.GetType("PhoneManager");
        var showPlanner = phone.Methods.SingleOrDefault(method => method.Name == "ShowPlanner");
        if (showPlanner is not null && showPlanner.Body.Instructions.All(i => i.OpCode == OpCodes.Ret || i.OpCode == OpCodes.Nop))
        {
            var planner = Hook("UnavailablePlanner");
            var phoneInstance = Field(phone, "instance");
            patched.Add(Exit(manager, "ApplyUITranslations", planner, il =>
                [il.Create(OpCodes.Ldsfld, phoneInstance), il.Create(OpCodes.Ldarg_0), il.Create(OpCodes.Call, locale)]));
            patched.Add(Exit(manager, "RevertUITranslations", planner, il =>
                [il.Create(OpCodes.Ldsfld, phoneInstance), il.Create(OpCodes.Ldnull)]));
        }

        using var buffer = new MemoryStream();
        game.Write(buffer);
        buffer.Position = 0;
        using var verified = ModuleDefinition.ReadModule(buffer);
        foreach (var binding in patched)
        {
            var method = Method(verified.GetType(binding.Type), binding.Method);
            if (method.Body.Instructions.Count(i => i.OpCode == OpCodes.Call &&
                    i.Operand is MethodReference call && call.FullName == binding.Hook) != binding.Exits)
                throw new InvalidDataException($"Interface hook failed read-back: {method.FullName}.");
        }
        var picker = Method(verified.GetType(languagePicker.DeclaringType.FullName), languagePicker.Name);
        var english = picker.Body.Instructions.Single(i => i.OpCode == OpCodes.Ldstr && (string)i.Operand == "English (Default)");
        if (english.Next?.Operand is not MethodReference translated || translated.FullName != getUi.FullName)
            throw new InvalidDataException("Missing language picker label lookup.");
        using var target = new FileStream(output, FileMode.CreateNew);
        buffer.Position = 0;
        buffer.CopyTo(target);
    }

    private static void TranslateLiteral(MethodDefinition method, string text, MethodReference instance, MethodReference translate)
    {
        method.Body.SimplifyMacros();
        var original = method.Body.Instructions.Single(i => i.OpCode == OpCodes.Ldstr && (string)i.Operand == text);
        var il = method.Body.GetILProcessor();
        original.OpCode = OpCodes.Call;
        original.Operand = instance;
        var source = il.Create(OpCodes.Ldstr, text);
        il.InsertAfter(original, source);
        il.InsertAfter(source, il.Create(OpCodes.Callvirt, translate));
        method.Body.OptimizeMacros();
    }

    private static (string Type, string Method, string Hook, int Exits) Exit(
        TypeDefinition type, string name, MethodReference hook, Func<ILProcessor, Instruction[]> args)
    {
        var method = Method(type, name);
        if (method.ReturnType.MetadataType != MetadataType.Void || method.Body.HasExceptionHandlers)
            throw new InvalidDataException($"Unexpected return contract: {method.FullName}.");
        var il = method.Body.GetILProcessor();
        method.Body.SimplifyMacros();
        var returns = method.Body.Instructions.Where(i => i.OpCode == OpCodes.Ret).ToArray();
        if (returns.Length == 0) throw new InvalidDataException($"Missing exit: {method.FullName}.");
        foreach (var exit in returns)
        {
            exit.OpCode = OpCodes.Nop;
            var cursor = exit;
            foreach (var instruction in args(il).Concat([il.Create(OpCodes.Call, hook), il.Create(OpCodes.Ret)]))
            {
                il.InsertAfter(cursor, instruction);
                cursor = instruction;
            }
        }
        method.Body.OptimizeMacros();
        return (type.FullName, name, hook.FullName, returns.Length);
    }

    private static MethodDefinition Method(TypeDefinition type, string name) => type.Methods.Single(m => m.Name == name);
    private static FieldDefinition Field(TypeDefinition type, string name) => type.Fields.Single(f => f.Name == name);
}
