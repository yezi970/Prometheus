namespace Prometheus.EditorForge.Models;

using System.Text.Json;
using System.Text.Json.Serialization;

/// <summary>
/// Represents a single saveable field parsed from a game save file.
/// Each field maps to a specific offset range in the binary save data.
/// </summary>
public sealed class SavableField
{
    /// <summary>Display name of the field (Chinese-friendly label).</summary>
    public string Name { get; set; } = string.Empty;

    /// <summary>CLR type name: Int32, Float32, String, Bool, Enum, Flags, ByteArray.</summary>
    public string Type { get; set; } = "Int32";

    /// <summary>Byte offset within the save file.</summary>
    public int Offset { get; set; }

    /// <summary>Number of bytes occupied by this field.</summary>
    public int Size { get; set; }

    /// <summary>Current or default value (as a string for flexibility).</summary>
    public string? Value { get; set; }

    /// <summary>Minimum allowed value for numeric types (optional).</summary>
    public string? MinValue { get; set; }

    /// <summary>Maximum allowed value for numeric types (optional).</summary>
    public string? MaxValue { get; set; }

    /// <summary>Human-readable description of what this field represents.</summary>
    public string Description { get; set; } = string.Empty;

    /// <summary>Whether this field should be treated as encrypted/obfuscated.</summary>
    public bool IsEncrypted { get; set; }

    /// <summary>For enum/flag types: the allowed value set.</summary>
    public Dictionary<int, string>? EnumValues { get; set; }

    /// <summary>For array types: the number of elements. -1 means variable-length.</summary>
    public int ArrayLength { get; set; } = -1;

    /// <summary>Endianness hint: 'LE' or 'BE'. Defaults to 'LE'.</summary>
    public string Endianness { get; set; } = "LE";

    /// <summary>Returns a deep-clone of this field.</summary>
    public SavableField Clone() => new()
    {
        Name = Name,
        Type = Type,
        Offset = Offset,
        Size = Size,
        Value = Value,
        MinValue = MinValue,
        MaxValue = MaxValue,
        Description = Description,
        IsEncrypted = IsEncrypted,
        EnumValues = EnumValues is not null
            ? new Dictionary<int, string>(EnumValues)
            : null,
        ArrayLength = ArrayLength,
        Endianness = Endianness,
    };
}

/// <summary>
/// Complete save file schema describing all editable fields for a game.
/// Serialisable to/from JSON for interchange between the AI analyser and editor generator.
/// </summary>
public sealed class SaveSchema
{
    /// <summary>Name of the game this schema targets.</summary>
    [JsonPropertyName("gameName")]
    public string GameName { get; set; } = "未知游戏";

    /// <summary>Identifier for the game engine (e.g. "Unity", "Unreal", "RenPy").</summary>
    [JsonPropertyName("engineId")]
    public string EngineId { get; set; } = "Unknown";

    /// <summary>Schema version for forward/backward compatibility.</summary>
    [JsonPropertyName("version")]
    public int Version { get; set; } = 1;

    /// <summary>Ordered list of saveable fields discovered by the AI analyser.</summary>
    [JsonPropertyName("fields")]
    public List<SavableField> Fields { get; set; } = [];

    /// <summary>Notes or warnings generated during schema extraction.</summary>
    [JsonPropertyName("notes")]
    public string? Notes { get; set; }

    /// <summary>Relative path pattern for save files (e.g. "save_*.dat").</summary>
    [JsonPropertyName("saveFilePattern")]
    public string SaveFilePattern { get; set; } = "save_*.dat";

    /// <summary>Returns a field by name, or null if not found.</summary>
    public SavableField? FindField(string name) =>
        Fields.FirstOrDefault(f => f.Name == name);

    /// <summary>
    /// Deserialise a SaveSchema from a JSON string.
    /// Uses System.Text.Json with case-insensitive matching and comments allowed.
    /// </summary>
    public static SaveSchema? LoadFromJson(string json)
    {
        if (string.IsNullOrWhiteSpace(json))
            return null;

        var options = new JsonSerializerOptions
        {
            PropertyNameCaseInsensitive = true,
            ReadCommentHandling = JsonCommentHandling.Skip,
            AllowTrailingCommas = true,
        };

        return JsonSerializer.Deserialize<SaveSchema>(json, options);
    }

    /// <summary>
    /// Deserialise a SaveSchema from a JSON file on disk.
    /// Returns null if the file is missing, empty, or malformed.
    /// </summary>
    public static SaveSchema? LoadFromFile(string filePath)
    {
        if (!File.Exists(filePath))
            return null;

        try
        {
            string json = File.ReadAllText(filePath);
            return LoadFromJson(json);
        }
        catch
        {
            return null;
        }
    }

    /// <summary>
    /// Serialise this schema to an indented JSON string.
    /// </summary>
    public string ToJson(bool indented = true)
    {
        var options = new JsonSerializerOptions
        {
            WriteIndented = indented,
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        };

        return JsonSerializer.Serialize(this, options);
    }

    /// <summary>Write this schema to a file on disk.</summary>
    public void SaveToFile(string filePath)
    {
        string json = ToJson();
        File.WriteAllText(filePath, json);
    }

    /// <summary>Returns the total byte footprint implied by the schema.</summary>
    public int TotalBytes => Fields.Count > 0
        ? Fields.Max(f => f.Offset + f.Size)
        : 0;

    /// <summary>Checks whether any field in the schema is marked as encrypted.</summary>
    public bool HasEncryptedFields => Fields.Any(f => f.IsEncrypted);

    /// <summary>Validates the schema for obvious problems (overlapping offsets, etc.).</summary>
    public List<string> Validate()
    {
        var issues = new List<string>();

        if (string.IsNullOrWhiteSpace(GameName))
            issues.Add("GameName 未设置");

        if (Fields.Count == 0)
            issues.Add("字段列表为空——无可编辑内容");

        // Check for overlapping byte ranges
        var sorted = Fields.OrderBy(f => f.Offset).ToList();
        for (int i = 0; i < sorted.Count - 1; i++)
        {
            int endA = sorted[i].Offset + sorted[i].Size;
            int startB = sorted[i + 1].Offset;
            if (endA > startB)
            {
                issues.Add($"字段 '{sorted[i].Name}' 和 '{sorted[i + 1].Name}' 的字节范围重叠");
            }
        }

        return issues;
    }
}
