package io.github.pymili.littleq.common;

import cn.dev33.satoken.exception.NotLoginException;
import cn.dev33.satoken.exception.NotPermissionException;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.validation.BindException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.servlet.NoHandlerFoundException;

import java.util.stream.Collectors;

/**
 * 全局异常处理器.
 * <p>
 * 统一捕获并处理 Controller 层抛出的异常，返回标准 Results 格式.
 * 避免敏感信息泄露，生产环境仅返回通用错误消息.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Slf4j
@RestControllerAdvice
public class GlobalExceptionHandler {

    // ==================== Sa-Token 异常 ====================

    /**
     * 处理 Sa-Token 未登录异常.
     *
     * @param e 未登录异常
     * @return 错误结果
     */
    @ExceptionHandler(NotLoginException.class)
    @ResponseStatus(HttpStatus.UNAUTHORIZED)
    public Results<Void> handleNotLoginException(NotLoginException e) {
        log.warn("未登录异常: {}", e.getMessage());
        return Results.fail(401, "请先登录");
    }

    /**
     * 处理 Sa-Token 无权限异常.
     *
     * @param e 无权限异常
     * @return 错误结果
     */
    @ExceptionHandler(NotPermissionException.class)
    @ResponseStatus(HttpStatus.FORBIDDEN)
    public Results<Void> handleNotPermissionException(NotPermissionException e) {
        log.warn("无权限异常: {}", e.getMessage());
        return Results.fail(403, "无权限访问");
    }

    // ==================== 请求相关异常 ====================

    /**
     * 处理请求方法不支持异常.
     *
     * @param e 请求方法不支持异常
     * @return 错误结果
     */
    @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
    @ResponseStatus(HttpStatus.METHOD_NOT_ALLOWED)
    public Results<Void> handleHttpRequestMethodNotSupportedException(HttpRequestMethodNotSupportedException e) {
        log.warn("请求方法不支持: {}", e.getMessage());
        return Results.fail(405, "不支持的请求方法: " + e.getMethod());
    }

    /**
     * 处理缺少请求参数异常.
     *
     * @param e 缺少请求参数异常
     * @return 错误结果
     */
    @ExceptionHandler(MissingServletRequestParameterException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Results<Void> handleMissingServletRequestParameterException(MissingServletRequestParameterException e) {
        log.warn("缺少请求参数: {}", e.getMessage());
        return Results.fail(400, "缺少参数: " + e.getParameterName());
    }

    /**
     * 处理请求体解析异常.
     *
     * @param e 请求体解析异常
     * @return 错误结果
     */
    @ExceptionHandler(HttpMessageNotReadableException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Results<Void> handleHttpMessageNotReadableException(HttpMessageNotReadableException e) {
        log.warn("请求体解析异常: {}", e.getMessage());
        return Results.fail(400, "请求体格式错误");
    }

    /**
     * 处理参数类型转换异常.
     *
     * @param e 参数类型转换异常
     * @return 错误结果
     */
    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Results<Void> handleMethodArgumentTypeMismatchException(MethodArgumentTypeMismatchException e) {
        log.warn("参数类型转换异常: {}", e.getMessage());
        return Results.fail(400, "参数类型错误: " + e.getName());
    }

    /**
     * 处理 404 异常.
     *
     * @param e 404 异常
     * @return 错误结果
     */
    @ExceptionHandler(NoHandlerFoundException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    public Results<Void> handleNoHandlerFoundException(NoHandlerFoundException e) {
        log.warn("资源未找到: {}", e.getRequestURL());
        return Results.fail(404, "请求的资源不存在");
    }

    // ==================== 参数校验异常 ====================

    /**
     * 处理参数校验异常（@Valid on RequestBody）.
     *
     * @param e 参数校验异常
     * @return 错误结果
     */
    @ExceptionHandler(MethodArgumentNotValidException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Results<Void> handleMethodArgumentNotValid(MethodArgumentNotValidException e) {
        String message = e.getBindingResult().getFieldErrors().stream()
                .map(error -> error.getField() + ": " + error.getDefaultMessage())
                .findFirst()
                .orElse("参数校验失败");
        log.warn("参数校验异常: {}", message);
        return Results.fail(400, message);
    }

    /**
     * 处理参数绑定异常（@Valid on Form）.
     *
     * @param e 绑定异常
     * @return 错误结果
     */
    @ExceptionHandler(BindException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Results<Void> handleBindException(BindException e) {
        String message = e.getBindingResult().getFieldErrors().stream()
                .map(error -> error.getField() + ": " + error.getDefaultMessage())
                .findFirst()
                .orElse("参数绑定失败");
        log.warn("参数绑定异常: {}", message);
        return Results.fail(400, message);
    }

    /**
     * 处理约束违反异常（@Validated on method params）.
     *
     * @param e 约束违反异常
     * @return 错误结果
     */
    @ExceptionHandler(ConstraintViolationException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Results<Void> handleConstraintViolationException(ConstraintViolationException e) {
        String message = e.getConstraintViolations().stream()
                .map(ConstraintViolation::getMessage)
                .collect(Collectors.joining(", "));
        log.warn("约束违反异常: {}", message);
        return Results.fail(400, message);
    }

    // ==================== 业务异常 ====================

    /**
     * 处理非法参数异常.
     *
     * @param e 非法参数异常
     * @return 错误结果
     */
    @ExceptionHandler(IllegalArgumentException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Results<Void> handleIllegalArgumentException(IllegalArgumentException e) {
        log.warn("非法参数异常: {}", e.getMessage());
        return Results.fail(400, e.getMessage());
    }

    /**
     * 处理非法状态异常.
     * <p>
     * 通常表示业务流程错误，如会话不存在等.
     * </p>
     *
     * @param e 非法状态异常
     * @return 错误结果
     */
    @ExceptionHandler(IllegalStateException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Results<Void> handleIllegalStateException(IllegalStateException e) {
        log.warn("非法状态异常: {}", e.getMessage());
        return Results.fail(400, e.getMessage());
    }

    // ==================== 服务端异常 ====================

    /**
     * 处理空指针异常.
     *
     * @param e 空指针异常
     * @return 错误结果
     */
    @ExceptionHandler(NullPointerException.class)
    @ResponseStatus(HttpStatus.INTERNAL_SERVER_ERROR)
    public Results<Void> handleNullPointerException(NullPointerException e) {
        log.error("空指针异常", e);
        return Results.fail(500, "服务内部错误");
    }

    /**
     * 处理其他未知异常.
     *
     * @param e 异常
     * @return 错误结果
     */
    @ExceptionHandler(Exception.class)
    @ResponseStatus(HttpStatus.INTERNAL_SERVER_ERROR)
    public Results<Void> handleException(Exception e) {
        log.error("系统异常: {}", e.getClass().getSimpleName(), e);
        return Results.fail(500, "服务内部错误");
    }

}