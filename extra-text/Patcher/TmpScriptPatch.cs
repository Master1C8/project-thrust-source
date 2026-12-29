using System.Security.Cryptography;
using Mono.Cecil;
using Mono.Cecil.Cil;
using Mono.Cecil.Rocks;

internal static class TmpScriptPatch
{
    private const string Original = "046875DDD93B856075959E78C0FAD7DBCD8B012EF78807B50D1BD24D19FF6275";

    internal static void Write(string original, string runtime, string output)
    {
        var bytes = File.ReadAllBytes(original);
        if (Convert.ToHexString(SHA256.HashData(bytes)) != Original)
            throw new InvalidDataException("Unexpected TextMesh Pro assembly for Private 0.8.3d.");
        if (Path.Exists(output)) throw new IOException($"Output already exists: {output}");
        using var module = ModuleDefinition.ReadModule(new MemoryStream(bytes));
        using var layout = ModuleDefinition.ReadModule(runtime);
        var text = module.GetType("TMPro.TMP_Text");
        var array = text.Fields.Single(f => f.Name == "m_TextBackingArray");
        var container = text.NestedTypes.Single(t => t.Name == "TextBackingContainer");
        var contents = container.Methods.Single(m => m.Name == "get_Text");
        var length = container.Methods.Single(m => m.Name == "get_Count");
        var construct = container.Methods.Single(m => m.IsConstructor);
        var populate = text.Methods.Single(m => m.Name == "PopulateTextBackingArray" && m.Parameters.Count == 1);
        var process = text.Methods.Single(m => m.Name == "PopulateTextProcessingArray");
        var layoutType = layout.GetType("Thrust.ScriptLayout.ScriptLayout");
        var prepare = module.ImportReference(layoutType.Methods
            .Single(m => m.Name == "Prepare" && m.Parameters.Count == 3));
        var spacing = module.ImportReference(layoutType.Methods.Single(m => m.Name == "CharacterSpacing"));
        var spacedMethods = new[]
        {
            AddScriptSpacing(text, "CalculatePreferredValues", 20, spacing),
            AddScriptSpacing(module.GetType("TMPro.TextMeshProUGUI"), "GenerateTextMesh", 5, spacing),
            AddScriptSpacing(module.GetType("TMPro.TextMeshPro"), "GenerateTextMesh", 5, spacing),
        };
        if (process.Body.HasExceptionHandlers) throw new InvalidDataException("Unexpected TMP processing handlers.");

        var il = process.Body.GetILProcessor();
        process.Body.SimplifyMacros();
        var originalEntry = process.Body.Instructions.First();
        var originalReturn = process.Body.Instructions.Single(i => i.OpCode == OpCodes.Ret);
        var saved = new VariableDefinition(container);
        var shaped = new VariableDefinition(module.TypeSystem.String);
        process.Body.Variables.Add(saved);
        process.Body.Variables.Add(shaped);
        process.Body.InitLocals = true;

        // The game still reads the unshaped backing text. Only TMP's parsed
        // display elements see the temporary glyph mapping.
        var tryStart = il.Create(OpCodes.Ldarg_0);
        var enterBody = il.Create(OpCodes.Nop);
        foreach (var instruction in new[]
        {
            il.Create(OpCodes.Ldarg_0),
            il.Create(OpCodes.Ldfld, array),
            il.Create(OpCodes.Stloc, saved),
            tryStart,
            il.Create(OpCodes.Ldloca, saved),
            il.Create(OpCodes.Call, contents),
            il.Create(OpCodes.Ldloca, saved),
            il.Create(OpCodes.Call, length),
            il.Create(OpCodes.Call, prepare),
            il.Create(OpCodes.Stloc, shaped),
            il.Create(OpCodes.Ldloc, shaped),
            il.Create(OpCodes.Brfalse, enterBody),
            il.Create(OpCodes.Ldarg_0),
            il.Create(OpCodes.Ldc_I4_1),
            il.Create(OpCodes.Newobj, construct),
            il.Create(OpCodes.Stfld, array),
            il.Create(OpCodes.Ldarg_0),
            il.Create(OpCodes.Ldloc, shaped),
            il.Create(OpCodes.Call, populate),
            enterBody,
        })
            il.InsertBefore(originalEntry, instruction);

        var finalReturn = il.Create(OpCodes.Ret);
        var restore = il.Create(OpCodes.Ldarg_0);
        originalReturn.OpCode = OpCodes.Leave;
        originalReturn.Operand = finalReturn;
        il.Append(restore);
        il.Append(il.Create(OpCodes.Ldloc, saved));
        il.Append(il.Create(OpCodes.Stfld, array));
        il.Append(il.Create(OpCodes.Endfinally));
        il.Append(finalReturn);
        process.Body.ExceptionHandlers.Add(new ExceptionHandler(ExceptionHandlerType.Finally)
        {
            TryStart = tryStart, TryEnd = restore, HandlerStart = restore, HandlerEnd = finalReturn,
        });
        process.Body.OptimizeMacros();

        using var buffer = new MemoryStream();
        module.Write(buffer);
        buffer.Position = 0;
        using var reopened = ModuleDefinition.ReadModule(buffer);
        var readBack = reopened.GetType(text.FullName).Methods.Single(m => m.Name == process.Name);
        if (readBack.Body.ExceptionHandlers.Count != 1 ||
            readBack.Body.Instructions.Count(i => i.Operand is MethodReference m && m.FullName == prepare.FullName) != 1)
            throw new InvalidDataException("TMP display patch failed read-back.");
        foreach (var method in spacedMethods)
        {
            var written = reopened.GetType(method.DeclaringType.FullName).Methods.Single(m => m.Name == method.Name);
            if (written.Body.Instructions.Count(i => i.Operand is MethodReference m && m.FullName == spacing.FullName) != 1)
                throw new InvalidDataException($"TMP spacing patch failed read-back: {method.FullName}.");
        }
        using var file = new FileStream(output, FileMode.CreateNew);
        buffer.Position = 0;
        buffer.CopyTo(file);
        Console.WriteLine($"Patched the pinned TMP text processing and spacing methods: {output}");
    }

    private static MethodDefinition AddScriptSpacing(TypeDefinition type, string name, int glyphIndex, MethodReference hook)
    {
        var method = type.Methods.Single(m => m.Name == name);
        var anchor = method.Body.Instructions.Single(i => i.OpCode == OpCodes.Ldfld &&
            i.Operand is FieldReference f && f.FullName == "System.Single TMPro.TMP_Text::m_characterSpacing");
        var glyph = method.Body.Variables[glyphIndex];
        method.Body.SimplifyMacros();
        var il = method.Body.GetILProcessor();
        var loadGlyph = il.Create(OpCodes.Ldloc, glyph);
        il.InsertAfter(anchor, loadGlyph);
        il.InsertAfter(loadGlyph, il.Create(OpCodes.Call, hook));
        method.Body.OptimizeMacros();
        return method;
    }
}
