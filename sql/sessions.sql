-- 聊天会话表
-- 每个 session 代表一个用户的聊天会话实例

CREATE TABLE sessions
(
    id         BIGINT      NOT NULL AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(64) NOT NULL UNIQUE COMMENT '会话唯一标识（UUID）',
    user_id    BIGINT      NOT NULL COMMENT '所属用户ID',
    title      VARCHAR(255) DEFAULT NULL COMMENT '会话标题',
    messages   JSON         DEFAULT NULL COMMENT '历史消息记录（JSON格式）',
    created_at TIMESTAMP    DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP    DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后活跃时间',

    INDEX idx_user_id (user_id)
) ENGINE = InnoDB
  DEFAULT CHARSET = utf8mb4 COMMENT ='聊天会话表';