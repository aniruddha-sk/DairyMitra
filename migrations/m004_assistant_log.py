"""
DairyPro AI assistant: privacy-minimal question log.

One new table, nothing else changes. The assistant itself needs no table
(conversation context lives in the user's own session); the log exists only
to measure quality (intent, language, outcome, latency) and to collect the
thumbs up / down feedback.

* Tenant-owned: `user_id` -> users.id ON DELETE CASCADE (deleting a dairy
  deletes its log); `staff_id` -> staff.id ON DELETE SET NULL.
* No answers and no business data are stored. The question text is stored
  only when ASSISTANT_LOG_QUESTIONS=1, with digits masked, max 300 chars.
* Rows older than ASSISTANT_LOG_RETENTION_DAYS (default 30) are purged by
  the application.

Additive and re-runnable, like 001-003.
"""
from migrations.runner import Step

VERSION = "004"
DESCRIPTION = "DairyPro AI assistant question log (tenant-owned, privacy-minimal)"

STEPS = [
    Step(
        description="create ai_question_log",
        sql="""CREATE TABLE `ai_question_log` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `staff_id` int DEFAULT NULL,
  `language` varchar(8) NOT NULL,
  `intent` varchar(40) NOT NULL,
  `confidence` decimal(4,3) NOT NULL DEFAULT '0.000',
  `outcome` enum('answered','no_data','clarify','refused','fallback','error') NOT NULL,
  `source` varchar(12) NOT NULL DEFAULT 'rules',
  `latency_ms` int NOT NULL DEFAULT '0',
  `question` varchar(300) DEFAULT NULL,
  `feedback` tinyint DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_ai_log_tenant_time` (`user_id`, `created_at`),
  KEY `ix_ai_log_time` (`created_at`),
  KEY `ix_ai_log_staff` (`staff_id`),
  CONSTRAINT `fk_ai_log_owner` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_ai_log_staff` FOREIGN KEY (`staff_id`) REFERENCES `staff` (`id`) ON DELETE SET NULL,
  CONSTRAINT `chk_ai_log_feedback` CHECK ((`feedback` IS NULL) OR (`feedback` IN (-1, 1)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
        applied=lambda s: s.table_exists("ai_question_log"),
    ),
]
