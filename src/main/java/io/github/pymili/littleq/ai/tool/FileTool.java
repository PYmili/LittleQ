package io.github.pymili.littleq.ai.tool;

import lombok.extern.slf4j.Slf4j;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.List;
import java.util.stream.Stream;

/**
 * 文件操作工具类.
 * <p>
 * 提供 AI 可调用的文件和目录操作功能，包括读取、列表和删除.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Slf4j
@Service
public class FileTool {

    /**
     * 读取指定文件的内容.
     *
     * @param filePath 文件的系统路径
     * @return 文件内容或错误信息
     */
    @Tool(name = "read_file", description = "读取指定路径的文件内容，返回文件文本")
    public String readFile(
            @ToolParam(description = "文件的绝对路径或相对路径")
            String filePath) {
        log.debug("读取文件路径：{}", filePath);

        // 参数校验：路径不能为空
        if (filePath == null || filePath.trim().isEmpty()) {
            return "read_file: File path cannot be empty";
        }

        // 转换为 Path 对象
        Path path = Paths.get(filePath);

        // 检查文件是否存在
        if (!Files.exists(path)) {
            return "read_file: File does not exist: " + filePath;
        }

        // 检查是否为普通文件（非目录）
        if (!Files.isRegularFile(path)) {
            return "read_file: Path is not a file: " + filePath;
        }

        // 读取文件内容
        try {
            String content = Files.readString(path, StandardCharsets.UTF_8);
            log.debug("文件读取成功，大小：{} 字符", content.length());
            return content;
        } catch (IOException e) {
            log.error("读取文件失败：{}", filePath, e);
            return "read_file: Failed to read file: " + e.getMessage();
        }
    }

    /**
     * 列出指定目录下的所有文件和子目录.
     *
     * @param dirPath 目录路径
     * @return 文件和目录列表
     */
    @Tool(name = "list_directory", description = "列出指定目录下的所有文件和子目录名称")
    public String listDirectory(
            @ToolParam(description = "目录的绝对路径或相对路径")
            String dirPath) {
        log.debug("列出目录：{}", dirPath);

        // 参数校验：路径不能为空
        if (dirPath == null || dirPath.trim().isEmpty()) {
            return "list_directory: Directory path cannot be empty";
        }

        // 转换为 Path 对象
        Path path = Paths.get(dirPath);

        // 检查目录是否存在
        if (!Files.exists(path)) {
            return "list_directory: Directory does not exist: " + dirPath;
        }

        // 检查是否为目录
        if (!Files.isDirectory(path)) {
            return "list_directory: Path is not a directory: " + dirPath;
        }

        // 遍历目录内容
        try (Stream<Path> stream = Files.list(path)) {
            // 格式化文件和目录列表
            List<String> items = stream
                    .map(p -> {
                        String name = p.getFileName().toString();
                        // 目录添加 [DIR] 前缀，文件添加 [FILE] 前缀
                        if (Files.isDirectory(p)) {
                            return "[DIR]  " + name;
                        } else {
                            return "[FILE] " + name;
                        }
                    })
                    .sorted()
                    .toList();

            // 空目录处理
            if (items.isEmpty()) {
                return "list_directory: Directory is empty: " + dirPath;
            }

            // 构建输出结果
            StringBuilder result = new StringBuilder();
            result.append("Directory: ").append(path.toAbsolutePath()).append("\n");
            result.append("-".repeat(40)).append("\n");
            for (String item : items) {
                result.append(item).append("\n");
            }
            return result.toString();
        } catch (IOException e) {
            log.error("列出目录失败：{}", dirPath, e);
            return "list_directory: Failed to list directory: " + e.getMessage();
        }
    }

    /**
     * 删除指定的文件.
     * <p>
     * 仅支持删除普通文件，不支持删除目录.
     * </p>
     *
     * @param filePath 文件路径
     * @return 删除结果或错误信息
     */
    @Tool(name = "delete_file", description = "删除指定路径的文件，仅支持删除普通文件")
    public String deleteFile(
            @ToolParam(description = "要删除的文件绝对路径或相对路径")
            String filePath) {
        log.debug("删除文件：{}", filePath);

        // 参数校验：路径不能为空
        if (filePath == null || filePath.trim().isEmpty()) {
            return "delete_file: File path cannot be empty";
        }

        // 转换为 Path 对象
        Path path = Paths.get(filePath);

        // 检查文件是否存在
        if (!Files.exists(path)) {
            return "delete_file: File does not exist: " + filePath;
        }

        // 检查是否为普通文件（非目录）
        if (!Files.isRegularFile(path)) {
            return "delete_file: Path is not a file (directories not supported): " + filePath;
        }

        // 执行删除操作
        try {
            Files.delete(path);
            log.info("文件删除成功：{}", filePath);
            return "delete_file: File deleted successfully: " + filePath;
        } catch (IOException e) {
            log.error("删除文件失败：{}", filePath, e);
            return "delete_file: Failed to delete file: " + e.getMessage();
        }
    }

    /**
     * 创建新文件并写入内容.
     * <p>
     * 如果父目录不存在会自动创建，如果文件已存在则会覆盖.
     * </p>
     *
     * @param filePath 文件路径
     * @param content  文件内容（可选，默认为空）
     * @return 创建结果或错误信息
     */
    @Tool(name = "create_file", description = "创建新文件并写入内容，如果文件已存在则覆盖")
    public String createFile(
            @ToolParam(description = "要创建的文件绝对路径或相对路径")
            String filePath,
            @ToolParam(description = "文件内容，可选，默认为空")
            String content) {
        log.debug("创建文件：{}", filePath);

        // 参数校验：路径不能为空
        if (filePath == null || filePath.trim().isEmpty()) {
            return "create_file: File path cannot be empty";
        }

        // 转换为 Path 对象
        Path path = Paths.get(filePath);

        // 检查父目录是否存在，不存在则创建
        Path parentDir = path.getParent();
        if (parentDir != null && !Files.exists(parentDir)) {
            try {
                Files.createDirectories(parentDir);
                log.debug("创建父目录：{}", parentDir);
            } catch (IOException e) {
                log.error("创建父目录失败：{}", parentDir, e);
                return "create_file: Failed to create parent directory: " + e.getMessage();
            }
        }

        // 检查路径是否为目录
        if (Files.exists(path) && Files.isDirectory(path)) {
            return "create_file: Path already exists as a directory: " + filePath;
        }

        // 写入文件内容
        try {
            String fileContent = (content != null) ? content : "";
            String writeFilePath = Files.writeString(path, fileContent, StandardCharsets.UTF_8)
                    .toAbsolutePath()
                    .toString();
            log.info("文件创建成功：{}", writeFilePath);
            return "create_file: File created successfully: " + writeFilePath;
        } catch (IOException e) {
            log.error("创建文件失败：{}", filePath, e);
            return "create_file: Failed to create file: " + e.getMessage();
        }
    }

}
