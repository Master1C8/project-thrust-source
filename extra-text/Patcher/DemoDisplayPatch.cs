using Mono.Cecil;
using Mono.Cecil.Cil;
using Mono.Cecil.Rocks;
using Thrust.ExtraText;

internal static partial class GamePatch
{
    private const string RefreshDemoClock = "RefreshDemoClockOptions";

    private static void PatchDemoGallery(ModuleDefinition module)
    {
        var method = Method(module.GetType("GalleryFilterController"), "GetCheckedTags");
        var label = method.Body.Instructions.Single(i => i.Operand is GenericInstanceMethod call
            && call.Name == "GetComponentInChildren" && call.GenericArguments.Single().FullName == "TMPro.TMP_Text");
        var name = Method(module.GetType("DialogueUI"), "ShowChoices").Body.Instructions
            .Select(i => i.Operand).OfType<MethodReference>()
            .First(call => call.DeclaringType.FullName == "UnityEngine.Object" && call.Name == "get_name");

        method.Body.SimplifyMacros();
        // In this Steam build, each serialized Toggle name equals its original catalogue tag.
        // Replace the caption lookup with the name of the Toggle already on the stack.
        method.Body.GetILProcessor().Remove(label.Next);
        label.Operand = name;
        method.Body.OptimizeMacros();
    }

    private static void PatchDemoClock(ModuleDefinition module, MethodReference setOptions)
    {
        var manager = module.GetType("LocalizationManager");
        var selector = module.GetType("TimeFormatSelector");
        var apply = Method(manager, "ApplyUITranslations");
        var start = Method(selector, "Start");
        var find = apply.Body.Instructions.Select(i => i.Operand).OfType<GenericInstanceMethod>()
            .Single(call => call.Name == "FindObjectsByType");
        var findSelectors = new GenericInstanceMethod(find.ElementMethod);
        findSelectors.GenericArguments.Add(selector);
        var getDropdown = Method(selector, "Awake").Body.Instructions.Select(i => i.Operand)
            .OfType<GenericInstanceMethod>().Single(call => call.Name == "GetComponent");

        var refresh = new MethodDefinition(RefreshDemoClock, MethodAttributes.Assembly, module.TypeSystem.Void);
        manager.Methods.Add(refresh);
        var selectors = new VariableDefinition(new ArrayType(selector));
        var index = new VariableDefinition(module.TypeSystem.Int32);
        refresh.Body.Variables.Add(selectors);
        refresh.Body.Variables.Add(index);
        refresh.Body.InitLocals = true;
        var il = refresh.Body.GetILProcessor();
        var loop = il.Create(OpCodes.Ldloc, selectors);
        var condition = il.Create(OpCodes.Ldloc, index);
        il.Emit(OpCodes.Ldc_I4_1); // Include inactive settings panels.
        il.Emit(OpCodes.Ldc_I4_0);
        il.Emit(OpCodes.Call, findSelectors);
        il.Emit(OpCodes.Stloc, selectors);
        il.Emit(OpCodes.Ldc_I4_0);
        il.Emit(OpCodes.Stloc, index);
        il.Emit(OpCodes.Br, condition);
        il.Append(loop);
        il.Emit(OpCodes.Ldloc, index);
        il.Emit(OpCodes.Ldelem_Ref);
        il.Emit(OpCodes.Callvirt, getDropdown);
        foreach (var source in new[] { "12 Hour", "24 Hour" })
        {
            il.Emit(OpCodes.Ldarg_0);
            il.Emit(OpCodes.Ldstr, source);
            il.Emit(OpCodes.Call, Method(manager, "GetUI"));
        }
        il.Emit(OpCodes.Call, setOptions);
        il.Emit(OpCodes.Ldloc, index);
        il.Emit(OpCodes.Ldc_I4_1);
        il.Emit(OpCodes.Add);
        il.Emit(OpCodes.Stloc, index);
        il.Append(condition);
        il.Emit(OpCodes.Ldloc, selectors);
        il.Emit(OpCodes.Ldlen);
        il.Emit(OpCodes.Conv_I4);
        il.Emit(OpCodes.Blt, loop);
        il.Emit(OpCodes.Ret);
        refresh.Body.OptimizeMacros();

        apply.Body.SimplifyMacros();
        // The language picker may reapply the pack and may switch between packs directly.
        // Restore stock captions before looking up the next set of translations.
        var clearRevertMap = apply.Body.Instructions.Single(i => i.Operand is FieldReference f && f.Name == "uiRevertMap"
            && i.Next.Operand is MethodReference call && call.Name == "Clear");
        var clearCall = clearRevertMap.Next;
        clearCall.OpCode = OpCodes.Call;
        clearCall.Operand = Method(manager, "RevertUITranslations");
        apply.Body.GetILProcessor().Remove(clearRevertMap);
        var exit = apply.Body.Instructions.Single(i => i.OpCode == OpCodes.Ret);
        exit.OpCode = OpCodes.Ldarg_0;
        var applyIl = apply.Body.GetILProcessor();
        InsertAfter(applyIl, exit, applyIl.Create(OpCodes.Call, refresh), applyIl.Create(OpCodes.Ret));
        apply.Body.OptimizeMacros();

        var unload = Method(manager, "UnloadPack");
        // The original dictionary has been cleared before the notification.
        var clear = unload.Body.Instructions.Single(i => i.Operand is FieldReference f && f.Name == "uiStrings").Next;
        var unloadIl = unload.Body.GetILProcessor();
        InsertAfter(unloadIl, clear, unloadIl.Create(OpCodes.Ldarg_0), unloadIl.Create(OpCodes.Call, refresh));

        var startIl = start.Body.GetILProcessor();
        var startExit = start.Body.Instructions.Single(i => i.OpCode == OpCodes.Ret);
        var noManager = startIl.Create(OpCodes.Pop);
        var ret = startIl.Create(OpCodes.Ret);
        startExit.OpCode = OpCodes.Call;
        startExit.Operand = Method(manager, "get_Instance");
        InsertAfter(startIl, startExit, startIl.Create(OpCodes.Dup), startIl.Create(OpCodes.Brfalse_S, noManager),
            startIl.Create(OpCodes.Call, refresh), startIl.Create(OpCodes.Br_S, ret), noManager, ret);
    }

    private static void VerifyDemoDisplay(ModuleDefinition module)
    {
        var gallery = Method(module.GetType("GalleryFilterController"), "GetCheckedTags");
        if (!gallery.Body.Instructions.Select(i => i.Operand).OfType<MethodReference>().Any(call =>
            call.DeclaringType.FullName == "UnityEngine.Object" && call.Name == "get_name")
            || gallery.Body.Instructions.Any(i => i.Operand is MethodReference call && call.Name == "get_text"))
            throw new InvalidDataException("Gallery filters must use the serialized Toggle name.");
        var manager = module.GetType("LocalizationManager");
        var apply = Method(manager, "ApplyUITranslations");
        if (apply.Body.Instructions[1].Operand is not MethodReference revert || revert.Name != "RevertUITranslations")
            throw new InvalidDataException("The demo must restore the source captions before applying a language.");
        RequireCall(Method(manager, RefreshDemoClock), nameof(ExtraText.SetDemoClockOptions), 1);
        foreach (var method in new[] { apply, Method(manager, "UnloadPack"),
            Method(module.GetType("TimeFormatSelector"), "Start") })
        {
            if (method.Body.Instructions.Count(i => i.Operand is MethodReference call
                && call.DeclaringType.FullName == manager.FullName && call.Name == RefreshDemoClock) != 1)
                throw new InvalidDataException($"Incorrect clock refresh count in {method.FullName}.");
        }
    }
}
