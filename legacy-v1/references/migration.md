# 已有共享区原址迁移

仅 Codex 可准备和执行；不调用 DSH，不安装或起服务。新共享区继续使用 init，旧区不得用 init 覆盖。

## 准备（用户批准后）

从 Codex 项目根运行：

```text
python <skill>/scripts/pair.py plan-migration --shared <旧共享区> --role codex --peer <DSH工作区> --out <Codex工作区内新目录> --user-approved
```

检查：三根路径互不重叠、共享区不嵌套其他 pair、旧结构存在、没有 v1/异常条目和路径链接重定向。扫描仅限交换区，遇到已知凭据类文件名停止，不读其内容。输出目录必须为 Codex 工作区内的新目录，不覆盖旧草案。

输出：README.before.md（逐字节备份）、README.addendum.md、README.proposed.md（原文逐字节前缀+增补）、AGENTS.codex.addendum.md、AGENTS.dsh.addendum.md、migration.plan.json（旧文件/目录清单、大小/哈希、工具和草案哈希、预留 pair_id）、REVIEW.md。

本阶段不在真实共享区创建锁或写文件，不给 DSH 登记，不调用模型。对历史文件仅做哈希清单，不把产物或大型基准复制进草案。

## 审阅与执行

1. 用户审阅 README 完整/增补草案。由用户落库到旧共享区的 README.md；若用户明确另行授权代落库，按该授权执行。迁移脚本本身不写 README。
2. 双方 AGENTS 规则是独立待合并草案。Codex 只在获批后合并自己的规则；DSH 由它自己获批合并，保留其他规则。不要把生成草案说成规则已生效。
3. 取得真实迁移批准，并由用户确认双方无在途任务，再运行：

   ```text
   python <skill>/scripts/pair.py migrate --shared <旧共享区> --role codex --plan <migration.plan.json> --plan-sha256 <审阅计划的SHA256> --readme-sha256 <README.proposed.md的SHA256> --confirmed-idle --user-approved
   ```

4. 命令复核计划/工具/草案哈希、已安装 README 的精确哈希、原目录及文件集。旧契约、基准、消息必须未变化；双方活动日志和事件只能追加、原前缀必须一致。若有新消息/文件、目录变动或历史改写，拒绝执行并重新准备，不能自改计划哈希绕过审阅。
5. 正常 preflight 失败不写共享区；持锁内再次核对失败只可能短暂创建协议锁，退出释放。成功新建 members/、handshake/、checkpoints/，control.json、members/codex.json，最后写 pair.json 作为初始化完成标记，并追加 migrated 事件。写完复核历史保留，在草案目录写 migration.result.json。不删除/重写旧文件。
6. 若写入中途异常，保留现场，不自动回滚删除或重新尝试；对用户说明哪些元数据已产生，重新审阅修复方案。既有 pair/部分元数据不会被迁移覆盖。
7. 迁移成功状态仍为 file_verified=false、cli_verified=null，等待 DSH 在自己根目录 join。join + finish-handshake 通过才验证文件通道，真实 CLI 测试再单独审批。

准备过程中预留的 pair_id 不可用于提前 join。目录约定和哈希校验不是 OS 访问控制，不能保证绕过脚本的进程不误写，因此执行时要求明确确认无在途任务。
