package io.github.pymili.littleq.ai.tool;

import lombok.extern.slf4j.Slf4j;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Service;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.Charset;
import java.util.concurrent.TimeUnit;

/**
 * 命令执行工具类.
 * <p>
 * 提供 AI 可调用的系统命令执行功能，支持 PowerShell 和 CMD.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Slf4j
@Service
public class CommandTool {

    /**
     * 默认命令执行超时时间（秒）.
     */
    private static final long DEFAULT_TIMEOUT_SECONDS = 300;

    /**
     * 执行 Windows PowerShell 命令.
     *
     * @param command PowerShell 命令字符串
     * @return 命令执行结果或错误信息
     */
    @Tool(name = "powershell_execute", description = "执行 Windows 平台 PowerShell 命令，返回命令输出结果")
    public String powerShellExecuteCommand(
            @ToolParam(description = "要执行的 PowerShell 命令")
            String command) {
        log.debug("执行 PowerShell 命令: {}", command);

        // 参数校验：命令不能为空
        if (command == null || command.trim().isEmpty()) {
            return "powershell_execute: Command cannot be empty";
        }

        // 构建 PowerShell 进程
        ProcessBuilder processBuilder = new ProcessBuilder(
                "powershell.exe",
                "-NoProfile",                   // 不加载用户配置文件
                "-ExecutionPolicy", "Bypass",   // 绕过执行策略限制
                "-Command", command);

        return executeProcess(processBuilder, "powershell_execute", command);
    }

    /**
     * 执行 Windows CMD 命令.
     *
     * @param command CMD 命令字符串
     * @return 命令执行结果或错误信息
     */
    @Tool(name = "cmd_execute", description = "执行 Windows 平台 CMD 命令，返回命令输出结果")
    public String cmdExecuteCommand(
            @ToolParam(description = "要执行的 CMD 命令")
            String command) {
        log.debug("执行 CMD 命令: {}", command);

        // 参数校验：命令不能为空
        if (command == null || command.trim().isEmpty()) {
            return "cmd_execute: Command cannot be empty";
        }

        // 构建 CMD 进程
        ProcessBuilder processBuilder = new ProcessBuilder(
                "cmd.exe",
                "/c",
                command);

        return executeProcess(processBuilder, "cmd_execute", command);
    }

    /**
     * 执行进程并返回结果.
     * <p>
     * 通用进程执行方法，处理输出读取、超时、异常等逻辑.
     * </p>
     *
     * @param processBuilder 进程构建器
     * @param toolName       工具名称（用于日志和错误信息）
     * @param command        执行的命令（用于日志）
     * @return 命令执行结果或错误信息
     */
    private String executeProcess(ProcessBuilder processBuilder, String toolName, String command) {
        // 合并错误流到标准输出流
        processBuilder.redirectErrorStream(true);

        Process process = null;
        StringBuilder output = new StringBuilder();

        try {
            // 启动进程
            process = processBuilder.start();

            // 读取命令输出（Windows 中文环境使用 GBK 编码）
            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(process.getInputStream(),
                            Charset.forName("GBK")))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    output.append(line).append("\n");
                }
            }

            // 等待进程执行完毕
            boolean finished = process.waitFor(DEFAULT_TIMEOUT_SECONDS, TimeUnit.SECONDS);
            if (!finished) {
                // 超时处理：强制终止进程
                process.destroyForcibly();
                log.warn("{} 命令执行超时: {}", toolName, command);
                return toolName + ": Command timeout (exceeded " + DEFAULT_TIMEOUT_SECONDS + " seconds)";
            }

            // 检查退出码
            int exitCode = process.exitValue();
            if (exitCode != 0) {
                log.warn("{} 命令执行失败，退出码: {}", toolName, exitCode);
                return String.format("%s: Command failed with exit code %d\nOutput: %s",
                        toolName, exitCode, output);
            }

            log.debug("{} 命令执行成功，输出长度: {}", toolName, output.length());
            return output.toString();

        } catch (IOException e) {
            log.error("{} 命令执行 IO 异常: {}", toolName, command, e);
            return toolName + ": IO error - " + e.getMessage();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            log.error("{} 命令执行被中断: {}", toolName, command, e);
            return toolName + ": Command interrupted";
        } finally {
            // 确保进程被销毁
            if (process != null && process.isAlive()) {
                process.destroyForcibly();
            }
        }
    }

}
