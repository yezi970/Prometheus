namespace Prometheus.EditorForge.Models;

/// <summary>
/// Strongly-typed enumeration of supported field data types
/// that the editor generator understands how to render and edit.
/// </summary>
public enum FieldType
{
    /// <summary>32-bit signed integer (System.Int32).</summary>
    Int32,

    /// <summary>32-bit IEEE 754 floating-point (System.Single).</summary>
    Float32,

    /// <summary>Null-terminated or fixed-length ASCII/UTF-8 string.</summary>
    String,

    /// <summary>Boolean value, typically 1 byte (0 = false, non-zero = true).</summary>
    Bool,

    /// <summary>Integer value from a discrete set of named constants.</summary>
    Enum,

    /// <summary>Bitfield where individual bits represent boolean flags.</summary>
    Flags,

    /// <summary>Raw byte sequence with no intrinsic structure.</summary>
    ByteArray,
}

/// <summary>
/// Resolved field definition used during code generation.
/// Wraps a SavableField with its resolved FieldType and utility helpers.
/// </summary>
public sealed class FieldDefinition
{
    public string Name { get; init; } = string.Empty;
    public FieldType FieldType { get; init; }
    public int Offset { get; init; }
    public int Size { get; init; }
    public string? DefaultValue { get; init; }
    public string? MinValue { get; init; }
    public string? MaxValue { get; init; }
    public string Description { get; init; } = string.Empty;
    public bool IsEncrypted { get; init; }
    public Dictionary<int, string>? EnumValues { get; init; }
    public int ArrayLength { get; init; } = -1;
    public string Endianness { get; init; } = "LE";

    /// <summary>Parse a string type name to a FieldType enum value.</summary>
    public static FieldType ParseFieldType(string typeName)
    {
        return typeName?.ToLowerInvariant() switch
        {
            "int32" or "int" or "int32_t" => FieldType.Int32,
            "float32" or "float" or "single" => FieldType.Float32,
            "string" or "str" => FieldType.String,
            "bool" or "boolean" => FieldType.Bool,
            "enum" or "enumeration" => FieldType.Enum,
            "flags" or "bitfield" => FieldType.Flags,
            "bytearray" or "byte[]" or "bytes" => FieldType.ByteArray,
            _ => FieldType.Int32, // safe fallback
        };
    }

    /// <summary>Create a FieldDefinition from a SavableField.</summary>
    public static FieldDefinition FromSavableField(SavableField f) => new()
    {
        Name = f.Name,
        FieldType = ParseFieldType(f.Type),
        Offset = f.Offset,
        Size = f.Size,
        DefaultValue = f.Value,
        MinValue = f.MinValue,
        MaxValue = f.MaxValue,
        Description = f.Description,
        IsEncrypted = f.IsEncrypted,
        EnumValues = f.EnumValues,
        ArrayLength = f.ArrayLength,
        Endianness = f.Endianness,
    };

    /// <summary>The C# type name used when declaring a variable for this field.</summary>
    public string CsTypeName => FieldType switch
    {
        FieldType.Int32 => "int",
        FieldType.Float32 => "float",
        FieldType.String => "string",
        FieldType.Bool => "bool",
        FieldType.Enum => "int",
        FieldType.Flags => "int",
        FieldType.ByteArray => "byte[]",
        _ => "int",
    };

    /// <summary>Whether this field can use a NumericUpDown control in WinForms.</summary>
    public bool IsNumeric => FieldType is FieldType.Int32 or FieldType.Float32;

    /// <summary>Whether this field has min/max constraints that should be enforced in the UI.</summary>
    public bool HasConstraints => !string.IsNullOrWhiteSpace(MinValue) || !string.IsNullOrWhiteSpace(MaxValue);

    /// <summary>Try to parse the default value into the correct C# literal.</summary>
    public string DefaultValueLiteral => FieldType switch
    {
        FieldType.Int32 => int.TryParse(DefaultValue, out int iv) ? iv.ToString() : "0",
        FieldType.Float32 => float.TryParse(DefaultValue,
            System.Globalization.NumberStyles.Float,
            System.Globalization.CultureInfo.InvariantCulture,
            out float fv) ? fv.ToString("F6", System.Globalization.CultureInfo.InvariantCulture) + "f" : "0f",
        FieldType.String => $"\"{DefaultValue ?? ""}\"",
        FieldType.Bool => bool.TryParse(DefaultValue, out bool bv) ? bv.ToString().ToLowerInvariant() : "false",
        FieldType.Enum => int.TryParse(DefaultValue, out int ev) ? ev.ToString() : "0",
        FieldType.Flags => int.TryParse(DefaultValue, out int fgv) ? fgv.ToString() : "0",
        FieldType.ByteArray => $"new byte[{Size}]",
        _ => "\"\"",
    };
}
