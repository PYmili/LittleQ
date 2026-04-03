package io.github.pymili.littleq.ai.tool;

import lombok.extern.slf4j.Slf4j;
import okhttp3.*;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Service;

import javax.net.ssl.*;
import java.io.IOException;
import java.security.SecureRandom;
import java.security.cert.X509Certificate;
import java.util.concurrent.TimeUnit;

/**
 * HTTP 请求工具类.
 * <p>
 * 提供 AI 可调用的 HTTP 请求功能，支持 GET、POST、PUT、DELETE 方法.
 * 使用 OkHttp 作为 HTTP 客户端，信任所有 SSL 证书.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Slf4j
@Service
public class HttpTool {

    /**
     * OkHttp 客户端实例.
     */
    private final OkHttpClient httpClient;

    /**
     * JSON 媒体类型.
     */
    private static final MediaType JSON_MEDIA_TYPE = MediaType.parse("application/json; charset=utf-8");

    /**
     * 默认连接超时时间（秒）.
     */
    private static final long DEFAULT_TIMEOUT_SECONDS = 300;

    /**
     * 构造函数，初始化 OkHttp 客户端.
     * <p>
     * 配置信任所有 SSL 证书，解决自签名证书或证书链不完整的问题.
     * </p>
     */
    public HttpTool() {
        this.httpClient = new OkHttpClient.Builder()
                .connectTimeout(DEFAULT_TIMEOUT_SECONDS, TimeUnit.SECONDS)
                .readTimeout(DEFAULT_TIMEOUT_SECONDS, TimeUnit.SECONDS)
                .writeTimeout(DEFAULT_TIMEOUT_SECONDS, TimeUnit.SECONDS)
                .sslSocketFactory(createInsecureSslSocketFactory(), createInsecureTrustManager())
                .hostnameVerifier((hostname, session) -> true)
                .build();
    }

    /**
     * 创建信任所有证书的 TrustManager.
     *
     * @return 信任所有证书的 X509TrustManager
     */
    private X509TrustManager createInsecureTrustManager() {
        return new X509TrustManager() {
            @Override
            public void checkClientTrusted(X509Certificate[] chain, String authType) {
                // 信任所有客户端证书
            }

            @Override
            public void checkServerTrusted(X509Certificate[] chain, String authType) {
                // 信任所有服务器证书
            }

            @Override
            public X509Certificate[] getAcceptedIssuers() {
                return new X509Certificate[0];
            }
        };
    }

    /**
     * 创建信任所有证书的 SSLSocketFactory.
     *
     * @return 配置好的 SSLSocketFactory
     */
    private SSLSocketFactory createInsecureSslSocketFactory() {
        try {
            SSLContext sslContext = SSLContext.getInstance("TLS");
            sslContext.init(null, new TrustManager[]{createInsecureTrustManager()}, new SecureRandom());
            return sslContext.getSocketFactory();
        } catch (Exception e) {
            log.error("创建 SSLSocketFactory 失败", e);
            throw new RuntimeException("Failed to create SSLSocketFactory", e);
        }
    }

    /**
     * 发送 HTTP GET 请求.
     *
     * @param url 请求 URL
     * @return 响应内容或错误信息
     */
    @Tool(name = "http_get", description = "发送 HTTP GET 请求，返回响应内容")
    public String httpGet(
            @ToolParam(description = "请求的完整 URL 地址")
            String url) {
        log.debug("发送 GET 请求: {}", url);

        // 参数校验：URL 不能为空
        if (url == null || url.trim().isEmpty()) {
            return "http_get: URL cannot be empty";
        }

        // 构建 GET 请求
        Request request = new Request.Builder()
                .url(url)
                .get()
                .build();

        return executeRequest(request, "http_get");
    }

    /**
     * 发送 HTTP POST 请求.
     *
     * @param url  请求 URL
     * @param body 请求体（JSON 格式）
     * @return 响应内容或错误信息
     */
    @Tool(name = "http_post", description = "发送 HTTP POST 请求，请求体为 JSON 格式，返回响应内容")
    public String httpPost(
            @ToolParam(description = "请求的完整 URL 地址")
            String url,
            @ToolParam(description = "请求体内容，JSON 格式字符串")
            String body) {
        log.debug("发送 POST 请求: {}, body: {}", url, body);

        // 参数校验：URL 不能为空
        if (url == null || url.trim().isEmpty()) {
            return "http_post: URL cannot be empty";
        }

        // 构建请求体（默认为空 JSON 对象）
        String requestBody = (body != null && !body.trim().isEmpty()) ? body : "{}";
        RequestBody requestBodyObj = RequestBody.create(requestBody, JSON_MEDIA_TYPE);

        // 构建 POST 请求
        Request request = new Request.Builder()
                .url(url)
                .post(requestBodyObj)
                .build();

        return executeRequest(request, "http_post");
    }

    /**
     * 发送 HTTP PUT 请求.
     *
     * @param url  请求 URL
     * @param body 请求体（JSON 格式）
     * @return 响应内容或错误信息
     */
    @Tool(name = "http_put", description = "发送 HTTP PUT 请求，请求体为 JSON 格式，返回响应内容")
    public String httpPut(
            @ToolParam(description = "请求的完整 URL 地址")
            String url,
            @ToolParam(description = "请求体内容，JSON 格式字符串")
            String body) {
        log.debug("发送 PUT 请求: {}, body: {}", url, body);

        // 参数校验：URL 不能为空
        if (url == null || url.trim().isEmpty()) {
            return "http_put: URL cannot be empty";
        }

        // 构建请求体（默认为空 JSON 对象）
        String requestBody = (body != null && !body.trim().isEmpty()) ? body : "{}";
        RequestBody requestBodyObj = RequestBody.create(requestBody, JSON_MEDIA_TYPE);

        // 构建 PUT 请求
        Request request = new Request.Builder()
                .url(url)
                .put(requestBodyObj)
                .build();

        return executeRequest(request, "http_put");
    }

    /**
     * 发送 HTTP DELETE 请求.
     *
     * @param url 请求 URL
     * @return 响应内容或错误信息
     */
    @Tool(name = "http_delete", description = "发送 HTTP DELETE 请求，返回响应内容")
    public String httpDelete(
            @ToolParam(description = "请求的完整 URL 地址")
            String url) {
        log.debug("发送 DELETE 请求: {}", url);

        // 参数校验：URL 不能为空
        if (url == null || url.trim().isEmpty()) {
            return "http_delete: URL cannot be empty";
        }

        // 构建 DELETE 请求
        Request request = new Request.Builder()
                .url(url)
                .delete()
                .build();

        return executeRequest(request, "http_delete");
    }

    /**
     * 执行 HTTP 请求并返回结果.
     * <p>
     * 通用请求执行方法，处理响应读取、异常等逻辑.
     * </p>
     *
     * @param request  HTTP 请求对象
     * @param toolName 工具名称（用于日志和错误信息）
     * @return 响应内容或错误信息
     */
    private String executeRequest(Request request, String toolName) {
        try (Response response = httpClient.newCall(request).execute()) {
            // 获取响应体
            ResponseBody responseBody = response.body();

            // 检查响应是否成功
            if (!response.isSuccessful()) {
                log.warn("{} 请求失败，状态码: {}", toolName, response.code());
                String errorBody = responseBody != null ? responseBody.string() : "No response body";
                return String.format("%s: Request failed with status %d\nResponse: %s",
                        toolName, response.code(), errorBody);
            }

            // 读取响应内容
            if (responseBody == null) {
                log.debug("{} 请求成功，响应体为空", toolName);
                return toolName + ": Success (empty response body)";
            }

            String content = responseBody.string();
            log.debug("{} 请求成功，响应长度: {}", toolName, content.length());
            return content;

        } catch (IOException e) {
            log.error("{} 请求 IO 异常: {}", toolName, request.url(), e);
            return toolName + ": IO error - " + e.getMessage();
        }
    }

}
