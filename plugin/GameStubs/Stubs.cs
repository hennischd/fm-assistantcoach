// Empty stand-ins for the parts of BepInEx, Unity and the game that the plugin calls, written from how the plugin uses
// them. They exist only so the plugin can be compiled without the game (CI, a cloud machine). They prove that the
// code is consistent, not that the game really has these members: only a build against the interop assemblies does.
using Il2CppInterop.Runtime.InteropTypes;

namespace BepInEx
{
    [AttributeUsage(AttributeTargets.Class)]
    public sealed class BepInPlugin(string id, string name, string version) : Attribute
    {
        public string Description => $"{id} {name} {version}";
    }
}

namespace BepInEx.Logging
{
    public class ManualLogSource
    {
        public void LogInfo(object data) => throw new NotSupportedException();
        public void LogDebug(object data) => throw new NotSupportedException();
        public void LogWarning(object data) => throw new NotSupportedException();
        public void LogError(object data) => throw new NotSupportedException();
    }
}

namespace BepInEx.Configuration
{
    public class ConfigEntry<T>
    {
        public T Value { get; set; }
    }

    public class ConfigFile
    {
        public ConfigEntry<T> Bind<T>(string section, string key, T value, string description) => throw new NotSupportedException();
    }
}

namespace BepInEx.Unity.IL2CPP
{
    public abstract class BasePlugin
    {
        public BepInEx.Logging.ManualLogSource Log { get; }
        public BepInEx.Configuration.ConfigFile Config { get; }
        public abstract void Load();
        public virtual bool Unload() => false;
        public T AddComponent<T>() where T : Il2CppObjectBase => throw new NotSupportedException();
    }
}

// UnityEngine.CoreModule really has these, without usable constructors (see NullableAttributes.cs in the plugin).
namespace System.Runtime.CompilerServices
{
    public sealed class NullableAttribute { private NullableAttribute() { } }
    public sealed class NullableContextAttribute { private NullableContextAttribute() { } }
}

namespace UnityEngine
{
    public class MonoBehaviour(IntPtr pointer) : Il2CppSystem.Object(pointer);

    public enum RuntimePlatform { OSXPlayer = 1, WindowsPlayer = 2 }

    public static class Application
    {
        public static string productName => throw new NotSupportedException();
        public static string version => throw new NotSupportedException();
        public static string unityVersion => throw new NotSupportedException();
        public static RuntimePlatform platform => throw new NotSupportedException();
    }
}

namespace Il2CppSystem
{
    public class Object(IntPtr pointer) : Il2CppObjectBase(pointer)
    {
        public Object() : this(IntPtr.Zero) { }
        public Type GetIl2CppType() => throw new NotSupportedException();
    }

    public class Type(IntPtr pointer) : Object(pointer)
    {
        public string Name => throw new NotSupportedException();
        public string FullName => throw new NotSupportedException();
        public bool IsEnum => throw new NotSupportedException();
    }

    public struct DateTime
    {
        public ulong _dateData;
    }

    public struct ReadOnlySpan<T>;

    public static class MemoryExtensions
    {
        public static ReadOnlySpan<char> AsSpan(string text) => throw new NotSupportedException();
    }
}

namespace Il2CppSystem.Collections.Generic
{
    public class List<T>(IntPtr pointer) : Il2CppSystem.Object(pointer)
    {
        public List() : this(IntPtr.Zero) { }
        public int Count => throw new NotSupportedException();
        public T this[int index] => throw new NotSupportedException();
        public void Add(T item) => throw new NotSupportedException();
    }

    public class KeyValuePair<TKey, TValue>
    {
        public TKey Key => throw new NotSupportedException();
        public TValue Value => throw new NotSupportedException();
    }

    public class Dictionary<TKey, TValue>(IntPtr pointer) : Il2CppSystem.Object(pointer)
    {
        public int Count => throw new NotSupportedException();
        public Enumerator GetEnumerator() => throw new NotSupportedException();

        public class Enumerator
        {
            public KeyValuePair<TKey, TValue> Current => throw new NotSupportedException();
            public bool MoveNext() => throw new NotSupportedException();
        }
    }
}

namespace SI.Core
{
    using Il2CppSystem.Collections.Generic;

    public class TypedValue(IntPtr pointer) : Il2CppSystem.Object(pointer)
    {
        public static TypedValue Create<T>(T value) => throw new NotSupportedException();
        public static TypedValue CreateCopyFrom(TypedValue value) => throw new NotSupportedException();
        public Il2CppSystem.Object Get() => throw new NotSupportedException();
        public string AsString() => throw new NotSupportedException();
    }

    public class NumericTypedValue(IntPtr pointer) : TypedValue(pointer);

    public class ReferenceTypedValue(IntPtr pointer) : TypedValue(pointer)
    {
        public Il2CppSystem.Object m_value => throw new NotSupportedException();
    }

    public struct DynamicNumber
    {
        public enum NumberKind { None, SignedWhole, UnsignedWhole, FloatingPoint }

        public struct Number
        {
            public long SignedWhole;
            public ulong UnsignedWhole;
            public double FloatingPoint;
        }

        public NumberKind _Kind_k__BackingField;
        public Number m_value;
    }

    public static class GameSubsystems
    {
        public static List<Il2CppSystem.Object> s_subsystems => throw new NotSupportedException();
    }

    public class Record(IntPtr pointer) : Dictionary<uint, TypedValue>(pointer);
}

namespace SI.Interop
{
    public struct IdPair
    {
        public uint m_id;
        public int m_value;
    }

    public class InteropReference(IntPtr pointer) : Il2CppSystem.Object(pointer)
    {
        public Il2CppSystem.Collections.Generic.List<IdPair> m_id => throw new NotSupportedException();
    }
}

namespace SI.Bindable
{
    using SI.Core;

    public class Bindings
    {
        public struct Key { public ulong m_key; }

        public enum NodeFlags { None }

        public class Node
        {
            public Key m_key;
            public string m_name;
            public Node m_firstChild;
            public Node m_nextSibling;
        }

        public class ValueChangedCallback
        {
            public static implicit operator ValueChangedCallback(Action<Key, TypedValue> action) => throw new NotSupportedException();
        }
    }

    public class BindingSubsystem
    {
        public Bindings.Node m_root;
        public TypedValue Get(ref Bindings.Key key) => throw new NotSupportedException();
        public void Unbind(ref Bindings.Key key, Bindings.ValueChangedCallback callback) => throw new NotSupportedException();
        public void Remove(ref Bindings.Key key) => throw new NotSupportedException();
    }

    public class RequestBuilder
    {
        public RequestBuilder AddContext(Il2CppSystem.ReadOnlySpan<char> name, TypedValue value) => throw new NotSupportedException();
        public Bindings.Key Bind(Il2CppSystem.ReadOnlySpan<char> path, Il2CppSystem.Object owner, Bindings.ValueChangedCallback callback) => throw new NotSupportedException();
    }

    public static class BindingUtils
    {
        public static Bindings.Key CreateUniqueChild(BindingSubsystem bindings, Bindings.Key parent, Il2CppSystem.ReadOnlySpan<char> prefix, Bindings.NodeFlags flags) => throw new NotSupportedException();
        public static Bindings.Key Request(BindingSubsystem bindings, Bindings.Key container, TypedValue source, string path, Il2CppSystem.Object owner, Bindings.ValueChangedCallback callback) => throw new NotSupportedException();
        public static RequestBuilder BuildRequest(BindingSubsystem bindings, Bindings.Key container, TypedValue source) => throw new NotSupportedException();
    }
}

namespace SI.Bindable.Reference.Core
{
    using Il2CppSystem.Collections.Generic;

    public struct PropertyID { public uint id; }
    public struct ContextID { public uint id; }
    public struct ReferenceID { public uint id; }

    public class BindingKind
    {
        public enum ValueKind { None }
        public ValueKind _Kind_k__BackingField;
        public Il2CppSystem.Type _Type_k__BackingField;
        public ReferenceID _Reference_k__BackingField;
        public bool _IsList_k__BackingField;
    }

    public class IdentifierInfo { public string Name => throw new NotSupportedException(); }
    public class PropertyIdentifierInfo : IdentifierInfo;
    public class ContextIdentifierInfo : IdentifierInfo;

    public class ReferenceIdentifierInfo : IdentifierInfo
    {
        public void GetProperties(List<PropertyID> properties) => throw new NotSupportedException();
        public BindingKind GetPropertyType(PropertyID id) => throw new NotSupportedException();
        public void GetContexts(PropertyID id, List<ContextID> contexts) => throw new NotSupportedException();
    }

    public class IdentifierSet<TSet, TInfo>
    {
        public static TSet Instance => throw new NotSupportedException();
        public Dictionary<uint, TInfo> m_idToInfo => throw new NotSupportedException();
        public bool HasID(uint id) => throw new NotSupportedException();
        public TInfo GetInfo(uint id) => throw new NotSupportedException();
    }

    public class PropertyIdentifierSet : IdentifierSet<PropertyIdentifierSet, PropertyIdentifierInfo>;
    public class ContextIdentifierSet : IdentifierSet<ContextIdentifierSet, ContextIdentifierInfo>;
    public class ReferenceIdentifierSet : IdentifierSet<ReferenceIdentifierSet, ReferenceIdentifierInfo>;
}

namespace FM.GamePlugin
{
    public struct GameDate
    {
        public static Il2CppSystem.DateTime ToDateTime(GameDate date) => throw new NotSupportedException();
    }

    public enum InteropEventIDs : uint
    {
        EventFmxFilterStoreFilter, EventFmxFilterRestoreFilter, EventFmxResetFilter, EventFmxFilterToggleQuickFilter,
        EventFmxSelectFilterEnabled, EventFmxSelectFilterCompareFlag, EventFmxSelectFilterValue
    }

    public class GameInteropSubsystem(IntPtr pointer) : Il2CppSystem.Object(pointer)
    {
        public void SendEvent(uint id, SI.Interop.InteropReference target, SI.Core.TypedValue data) => throw new NotSupportedException();
    }
}

namespace FM.UI
{
    using Il2CppSystem.Collections.Generic;
    using SI.Bindable;
    using SI.Bindable.Reference.Core;

    public static class EmbeddedDataHandler
    {
        public static BindingSubsystem s_bindingSubsystem;
    }

    public class DatabaseRecordReference(IntPtr pointer) : SI.Interop.InteropReference(pointer)
    {
        public int m_index => throw new NotSupportedException();
    }

    public static class PersonReference
    {
        public static void GetPropertiesInternal(List<PropertyID> properties) => throw new NotSupportedException();
        public static BindingKind GetPropertyTypeInternal(uint id) => throw new NotSupportedException();
        public static void GetContextsInternal(uint id, List<ContextID> contexts) => throw new NotSupportedException();
        public static string GetPropertyDescriptionInternal(uint id) => throw new NotSupportedException();
    }

    public static class TeamReference
    {
        public static void GetPropertiesInternal(List<PropertyID> properties) => throw new NotSupportedException();
        public static BindingKind GetPropertyTypeInternal(uint id) => throw new NotSupportedException();
        public static void GetContextsInternal(uint id, List<ContextID> contexts) => throw new NotSupportedException();
        public static string GetPropertyDescriptionInternal(uint id) => throw new NotSupportedException();
    }

    public static class ClubReference
    {
        public static void GetPropertiesInternal(List<PropertyID> properties) => throw new NotSupportedException();
        public static BindingKind GetPropertyTypeInternal(uint id) => throw new NotSupportedException();
        public static void GetContextsInternal(uint id, List<ContextID> contexts) => throw new NotSupportedException();
        public static string GetPropertyDescriptionInternal(uint id) => throw new NotSupportedException();
    }
}
