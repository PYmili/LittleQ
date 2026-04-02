package io.github.pymili.littleq.common;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

/**
 * REST API 统一响应结果类.
 * <p>
 * 用于封装所有 API 接口的返回数据，保持响应格式一致.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class Results<T> {

    /**
     * 响应状态码.
     */
    private Integer code;

    /**
     * 响应消息.
     */
    private String msg;

    /**
     * 响应数据.
     */
    private T data;

    /**
     * 成功响应（无数据）.
     *
     * @return 成功结果
     */
    public static <T> Results<T> ok() {
        return Results.<T>builder()
                .code(200)
                .msg("success")
                .build();
    }

    /**
     * 成功响应（带数据）.
     *
     * @param data 响应数据
     * @return 成功结果
     */
    public static <T> Results<T> ok(T data) {
        return Results.<T>builder()
                .code(200)
                .msg("success")
                .data(data)
                .build();
    }

    /**
     * 成功响应（带消息和数据）.
     *
     * @param msg  响应消息
     * @param data 响应数据
     * @return 成功结果
     */
    public static <T> Results<T> ok(String msg, T data) {
        return Results.<T>builder()
                .code(200)
                .msg(msg)
                .data(data)
                .build();
    }

    /**
     * 失败响应.
     *
     * @param code 状态码
     * @param msg  错误消息
     * @return 失败结果
     */
    public static <T> Results<T> fail(Integer code, String msg) {
        return Results.<T>builder()
                .code(code)
                .msg(msg)
                .build();
    }

    /**
     * 失败响应（默认 400）.
     *
     * @param msg 错误消息
     * @return 失败结果
     */
    public static <T> Results<T> fail(String msg) {
        return fail(400, msg);
    }

}