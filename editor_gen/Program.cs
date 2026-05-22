using Prometheus.EditorForge.Generators;
using Prometheus.EditorForge.Models;

namespace Prometheus.EditorForge;

/// <summary>
/// EditorForge — CLI entry point.
/// Reads a save schema JSON produced by the AI analyser and generates
/// a standalone save-file editor application (WinForms or HTML).
///
/// Usage:
///   EditorForge --schema schema.json --output ./output --format winforms
///   EditorForge --schema schema.json --output ./output --format html
/// </summary>
public static class Program
{
    private static string _schemaPath = "schema.json";
    private static string _outputDir = "./output";
    private static string _format = "winforms";
    private static bool _verbose;

    public static int Main(string[] args)
    {
        Console.OutputEncoding = System.Text.Encoding.UTF8;
        Console.WriteLine("🔥 普罗米修斯 EditorForge — 存档编辑器生成器");
        Console.WriteLine("================================================");

        if (!ParseArgs(args))
        {
            PrintUsage();
            return 1;
        }

        // --- Load schema ---
        if (!File.Exists(_schemaPath))
        {
            Console.Error.WriteLine($"❌ 错误：找不到 Schema 文件 '{_schemaPath}'");
            return 2;
        }

        SaveSchema? schema;
        try
        {
            schema = SaveSchema.LoadFromFile(_schemaPath);
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine($"❌ 错误：解析 Schema 文件失败 —— {ex.Message}");
            return 3;
        }

        if (schema is null)
        {
            Console.Error.WriteLine("❌ 错误：Schema 文件为空或格式无效");
            return 3;
        }

        Console.WriteLine($"📄 已加载 Schema: {schema.GameName} (引擎: {schema.EngineId}, 版本: {schema.Version})");
        Console.WriteLine($"📊 字段数量: {schema.Fields.Count}");

        // --- Validate schema ---
        var issues = schema.Validate();
        foreach (var issue in issues)
        {
            Console.WriteLine($"⚠️  警告: {issue}");
        }

        if (schema.HasEncryptedFields)
        {
            Console.WriteLine("🔐 注意：Schema 包含加密字段。生成的编辑器将包含解密占位符。");
        }

        // --- Handle empty schema edge case ---
        if (schema.Fields.Count == 0)
        {
            Console.WriteLine("⚠️  警告：Schema 中没有字段。将生成空编辑器框架。");
        }

        // --- Resolve field definitions ---
        var definitions = schema.Fields
            .Select(SavableField => FieldDefinition.FromSavableField(SavableField))
            .ToList();

        // --- Generate ---
        Directory.CreateDirectory(_outputDir);

        try
        {
            switch (_format.ToLowerInvariant())
            {
                case "winforms":
                    GenerateWinForms(schema, definitions);
                    break;
                case "html":
                    GenerateHtml(schema, definitions);
                    break;
                default:
                    Console.Error.WriteLine($"❌ 错误：不支持的输出格式 '{_format}'。请使用 winforms 或 html。");
                    return 4;
            }
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine($"❌ 生成过程中发生错误: {ex.Message}");
            if (_verbose)
                Console.Error.WriteLine(ex.StackTrace);
            return 5;
        }

        Console.WriteLine("✅ 编辑器生成完成！");
        return 0;
    }

    /// <summary>Generate a WinForms C# application.</summary>
    private static void GenerateWinForms(SaveSchema schema, List<FieldDefinition> definitions)
    {
        var generator = new WinFormsGenerator(schema, definitions);
        string code = generator.Generate();

        string outputFile = Path.Combine(_outputDir, $"{SanitiseFileName(schema.GameName)}Editor.cs");
        File.WriteAllText(outputFile, code);
        Console.WriteLine($"✅ WinForms 编辑器已生成: {outputFile}");

        // Also emit a build script for convenience
        string buildScript = GenerateBuildScript(schema.GameName, outputFile);
        string scriptFile = Path.Combine(_outputDir, "build.bat");
        File.WriteAllText(scriptFile, buildScript);
        Console.WriteLine($"📝 构建脚本已生成: {scriptFile}");
    }

    /// <summary>Generate a standalone HTML editor.</summary>
    private static void GenerateHtml(SaveSchema schema, List<FieldDefinition> definitions)
    {
        var generator = new HtmlGenerator(schema, definitions);
        string html = generator.Generate();

        string outputFile = Path.Combine(_outputDir, $"{SanitiseFileName(schema.GameName)}Editor.html");
        File.WriteAllText(outputFile, html, System.Text.Encoding.UTF8);
        Console.WriteLine($"✅ HTML 编辑器已生成: {outputFile}");
    }

    /// <summary>
    /// Produce a Windows batch file that compiles the generated WinForms source
    /// into a standalone .exe using the .NET 8 SDK.
    /// </summary>
    private static string GenerateBuildScript(string gameName, string sourceFile)
    {
        string safeName = SanitiseFileName(gameName);
        string sourceFileName = Path.GetFileName(sourceFile);
        return $$"""
            @echo off
            echo 正在编译 {{safeName}} 存档编辑器...
            dotnet new console -n {{safeName}}Editor --force -o .\{{safeName}}Editor
            copy /Y "{{sourceFileName}}" ".\{{safeName}}Editor\Program.cs"
            cd {{safeName}}Editor
            dotnet add package System.Text.Json --version 8.0.4
            dotnet build -c Release
            echo 编译完成！输出位置: .\{{safeName}}Editor\bin\Release\net8.0\{{safeName}}Editor.exe
            cd ..
            """;
    }

    /// <summary>Remove characters that are invalid in file names.</summary>
    private static string SanitiseFileName(string name)
    {
        char[] invalid = Path.GetInvalidFileNameChars();
        var sanitised = new string(name.Where(c => !invalid.Contains(c)).ToArray());
        return string.IsNullOrWhiteSpace(sanitised) ? "Game" : sanitised;
    }

    /// <summary>Parse CLI arguments: --schema, --output, --format, --verbose.</summary>
    private static bool ParseArgs(string[] args)
    {
        for (int i = 0; i < args.Length; i++)
        {
            switch (args[i].ToLowerInvariant())
            {
                case "--schema":
                case "-s":
                    if (i + 1 < args.Length)
                        _schemaPath = args[++i];
                    else return false;
                    break;

                case "--output":
                case "-o":
                    if (i + 1 < args.Length)
                        _outputDir = args[++i];
                    else return false;
                    break;

                case "--format":
                case "-f":
                    if (i + 1 < args.Length)
                        _format = args[++i].ToLowerInvariant();
                    else return false;
                    break;

                case "--verbose":
                case "-v":
                    _verbose = true;
                    break;

                case "--help":
                case "-h":
                    return false;

                default:
                    Console.Error.WriteLine($"未知参数: {args[i]}");
                    return false;
            }
        }

        return true;
    }

    private static void PrintUsage()
    {
        Console.WriteLine("""
            用法:
              EditorForge --schema <path> --output <dir> [--format winforms|html] [--verbose]

            参数:
              --schema, -s     Schema JSON 文件路径 (必填)
              --output, -o     输出目录 (默认 ./output)
              --format, -f     输出格式: winforms 或 html (默认 winforms)
              --verbose, -v    显示详细输出
              --help, -h       显示此帮助信息

            示例:
              EditorForge --schema mygame_schema.json --output ./mygame_editor --format winforms
              EditorForge --schema mygame_schema.json --output ./mygame_web --format html
            """);
    }
}
