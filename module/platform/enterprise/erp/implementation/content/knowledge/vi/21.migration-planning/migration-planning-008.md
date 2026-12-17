# Cơ chế chạy lại, rollback và lưu vết từng batch nạp

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lần chạy migration, batch, attempt, retry, rerun, replay, rollback và compensating transaction.
2. Thiết kế batch nạp dữ liệu ERP với phạm vi, khóa định danh, dependency, checkpoint, trạng thái và điều kiện hoàn tất rõ ràng.
3. Áp dụng idempotency, kiểm soát trùng và cơ chế commit phù hợp để chạy lại an toàn khi lỗi giữa chừng.
4. Phân loại lỗi tạm thời, lỗi dữ liệu, lỗi cấu hình và kết quả không xác định để quyết định retry, sửa dữ liệu, replay hay dừng.
5. Lựa chọn rollback kỹ thuật, khôi phục backup hoặc bút toán/giao dịch bù theo trạng thái thực tế của dữ liệu đích.
6. Lưu vết đầy đủ từng batch và từng bản ghi để có thể tái hiện, đối soát, giải thích và kiểm toán.
7. Xây dựng tiêu chí nghiệm thu, test case và quy trình vận hành migration rehearsal, cutover và xử lý sau go-live.

Bài thuộc chương **Kế hoạch di chuyển** của **ERP_IMPLEMENTATION**. Dự án ERP phải tổ chức trích xuất, làm sạch, ánh xạ, nạp và đối soát dữ liệu từ các hệ thống hiện hữu sang nền tảng mới; dữ liệu có thể gồm danh mục khách hàng/nhà cung cấp, hàng hóa, số dư, tồn kho, đơn hàng mở, hóa đơn và lịch sử giao dịch. Cơ chế chạy lại, rollback và lưu vết từng batch giúp kiểm soát lỗi trong quá trình nạp, tránh tạo dữ liệu trùng hoặc làm sai số liệu, đồng thời cung cấp bằng chứng cho quyết định cutover và nghiệm thu.

## 1. Vì sao migration cần cơ chế chạy lại và rollback?

Một lần nạp dữ liệu có thể thất bại vì nhiều nguyên nhân: file nguồn sai định dạng, mapping thiếu, dữ liệu tham chiếu chưa tồn tại, database timeout, mất kết nối, hết dung lượng, API đích giới hạn tốc độ hoặc người vận hành dừng job. Lỗi có thể xảy ra sau khi một phần dữ liệu đã được ghi vào ERP.

Nếu không biết chính xác phần nào đã được nạp, chạy lại toàn bộ có thể:

- Tạo khách hàng, nhà cung cấp hoặc chứng từ trùng.
- Cộng tồn kho hoặc số dư hai lần.
- Tạo lại các dòng đơn hàng hoặc liên kết sai chứng từ.
- Gửi lặp sự kiện sang WMS, CRM, ngân hàng hoặc dịch vụ hóa đơn.
- Ghi đè dữ liệu đã được người dùng sửa sau lần nạp đầu.
- Làm sai số lượng và giá trị đối soát.
- Khiến đội dự án không thể xác định dữ liệu nào đến từ nguồn, lần chạy hoặc quyết định nào.

Ngược lại, nếu xóa dữ liệu đích một cách tùy tiện để “làm lại từ đầu”, có thể xóa giao dịch đã được người dùng xử lý hoặc đã tạo tác động kho/kế toán. Vì vậy, trước khi chạy migration phải xác định **đơn vị chạy, cách nhận diện bản ghi, ranh giới commit, trạng thái từng batch, quy tắc chạy lại và phương án khôi phục**.

Một quy trình migration đáng tin cậy không chỉ trả lời “job có chạy xong không”, mà phải trả lời:

- Đã xử lý những bản ghi nào, từ nguồn nào?
- Bản ghi nào được nạp, bị từ chối, đang chờ hay có kết quả chưa xác định?
- Batch đã commit tới checkpoint nào?
- Nếu chạy lại, hệ thống sẽ bỏ qua, cập nhật hay tạo mới?
- Nếu cần rollback, dữ liệu nào có thể đảo an toàn và dữ liệu nào đã phát sinh tác động bên ngoài?
- Ai đã chạy, ai phê duyệt và bằng chứng đối soát nằm ở đâu?

## 2. Phân biệt các khái niệm vận hành

Các thuật ngữ thường bị dùng thay thế nhau nhưng có ý nghĩa khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Migration run** | Một chiến dịch/lần chạy tổng thể theo một kế hoạch và manifest xác định | Chạy migration rehearsal lần 3 cho dữ liệu tồn kho đầu kỳ |
| **Batch** | Một nhóm bản ghi hoặc đơn vị dữ liệu được xử lý cùng nhau | Batch WH01-OPENING-0004 gồm 500 dòng tồn kho |
| **Attempt** | Một lần thực thi cụ thể của batch hoặc run | Attempt 1 lỗi timeout; attempt 2 chạy lại |
| **Retry** | Thử lại một thao tác/bản ghi bị lỗi theo chính sách | Gửi lại một API request sau lỗi 503 |
| **Rerun** | Chạy lại một phần hoặc toàn bộ batch/run theo cùng hoặc phiên bản cấu hình đã xác định | Chạy lại batch sau khi sửa mapping UOM |
| **Replay** | Phát lại sự kiện/thông điệp đã lưu để tái xử lý theo cơ chế được kiểm soát | Replay các message trong dead-letter queue |
| **Rollback** | Đưa trạng thái kỹ thuật/dữ liệu về một trạng thái trước đó bằng thao tác đảo hoặc khôi phục | Hủy một batch chưa được sử dụng và xóa các bản ghi staging/đích theo quy trình được phép |
| **Compensating transaction** | Tạo giao dịch đối ứng để bù tác động đã phát sinh, giữ dấu vết giao dịch gốc | Tạo phiếu đảo tồn hoặc bút toán đảo thay vì xóa chứng từ đã ghi sổ |
| **Restore** | Khôi phục dữ liệu/hệ thống từ backup hoặc snapshot | Restore database về điểm phục hồi đã chọn |
| **Reconciliation** | Đối chiếu nguồn, staging, đích và kết quả nghiệp vụ | So tổng số lượng tồn theo mã hàng × kho trước và sau nạp |

### 2.1. Retry không đồng nghĩa rollback

Retry nhằm tiếp tục một thao tác có thể thực hiện lại an toàn. Rollback nhằm đảo hoặc khôi phục tác động đã xảy ra. Nếu một API timeout sau khi ERP đã ghi nhận chứng từ nhưng phản hồi không về, gửi lại mà không có idempotency có thể tạo chứng từ thứ hai. Đây là trường hợp kết quả chưa xác định; cần truy vấn trạng thái theo khóa giao dịch hoặc đối soát trước khi retry.

### 2.2. Rerun không nhất thiết chạy lại toàn bộ

Một batch có thể gồm 10.000 dòng, trong đó 9.950 dòng thành công và 50 dòng bị từ chối do mã UOM chưa ánh xạ. Nếu thiết kế có trạng thái từng dòng và khóa chống trùng, có thể sửa mapping rồi chạy lại 50 dòng lỗi. Nếu batch dùng transaction nguyên tử và toàn bộ đã rollback, phải chạy lại toàn batch theo đúng cơ chế. Quyết định phụ thuộc ranh giới commit đã thiết kế trước.

### 2.3. Rollback không phải lúc nào cũng là xóa

Sau khi phiếu nhận hàng đã cập nhật tồn, đơn vị kho có thể đã lấy hàng, chuyển vị trí hoặc xuất tiếp. Sau khi bút toán đã ghi sổ, kỳ kế toán có thể đã được khóa. Sau khi thông điệp đã sang WMS, hệ thống đích có thể đã thực hiện giao dịch. Khi đó, xóa bản ghi migration có thể làm lịch sử và số liệu giữa các hệ thống mất nhất quán. Cần đánh giá tác động và dùng chứng từ đảo/điều chỉnh hoặc forward-fix được phê duyệt.

## 3. Xác định đơn vị migration và phạm vi batch

Batch nên được chia theo cách dữ liệu có thể kiểm soát và đối soát, không chỉ theo số dòng tùy ý.

Các chiều chia batch thường gặp:

- **Entity:** khách hàng, nhà cung cấp, hàng hóa, tài khoản, tồn kho, số dư, đơn hàng mở.
- **Pháp nhân/đơn vị:** company, business unit, chi nhánh.
- **Kho hoặc địa điểm:** warehouse, location, bin.
- **Kỳ dữ liệu:** số dư đầu kỳ, giao dịch mở tại ngày chốt, lịch sử theo tháng.
- **Nguồn:** hệ thống cũ, file, database hoặc API.
- **Phạm vi khóa:** dải mã, partition, nhóm bản ghi hoặc ngày cập nhật.
- **Dependency:** danh mục phải có trước giao dịch tham chiếu.
- **Mức rủi ro:** dữ liệu master, số dư, tồn kho, chứng từ chưa hoàn tất hoặc dữ liệu có tác động tài chính.

### 3.1. Chia batch quá lớn hoặc quá nhỏ

| Cách chia | Lợi ích | Rủi ro |
|---|---|---|
| Batch rất lớn | Ít lần khởi chạy, ít overhead điều phối | Lỗi khó khoanh vùng, rollback lâu, transaction dài, khó tiếp tục từ checkpoint |
| Batch rất nhỏ | Dễ cô lập lỗi và chạy lại từng phần | Overhead lớn, nhiều log/manifest, dễ vượt giới hạn API hoặc làm khó đối soát tổng |
| Batch theo nhóm nghiệp vụ/khóa | Dễ gắn owner, dependency và reconciliation | Cần thiết kế partition, ranh giới dữ liệu và quy tắc liên kết cẩn thận |

Chọn kích thước batch dựa trên năng lực nền tảng, thời gian cửa sổ cutover, kích thước payload, giới hạn API/database, dependency và khả năng khôi phục. Một batch không nên trộn các nhóm có chính sách commit/rollback khác nhau nếu không có lý do rõ.

### 3.2. Đơn vị xử lý và tính toàn vẹn nghiệp vụ

Một dòng dữ liệu có thể phụ thuộc nhiều bản ghi. Ví dụ đơn bán gồm header và các line; một phiếu nhận có nhiều dòng theo kho; số dư công nợ có quan hệ khách hàng, tài khoản và kỳ. Không được chia header và line vào các batch không thể kiểm soát thứ tự hoặc tính toàn vẹn.

Cần xác định **aggregate hoặc transaction boundary** phù hợp: nhóm bản ghi nào phải cùng thành công hoặc cùng thất bại để không tạo dữ liệu nửa vời. Nếu không thể commit toàn bộ một aggregate trong một transaction, cần có trạng thái trung gian và cơ chế bù/hoàn tất rõ ràng.

## 4. Vòng đời của một migration run và batch

Mỗi run và batch nên có trạng thái được định nghĩa, không chỉ dựa vào tên file hoặc dòng log cuối cùng.

### 4.1. Trạng thái run tham khảo

| Trạng thái | Ý nghĩa |
|---|---|
| PLANNED | Đã tạo kế hoạch, chưa thực thi |
| VALIDATED | Manifest, nguồn, mapping, quyền và điều kiện đầu vào đã được kiểm tra |
| RUNNING | Đang xử lý |
| PARTIAL | Một phần batch/bản ghi đã hoàn tất, một phần lỗi hoặc chờ |
| FAILED | Không thể tiếp tục theo điều kiện hiện tại |
| RECONCILING | Đang đối soát kết quả |
| ACCEPTED | Kết quả đạt tiêu chí và được người có thẩm quyền xác nhận |
| ROLLBACK_PENDING | Đã quyết định rollback nhưng chưa hoàn tất |
| ROLLED_BACK | Tác động trong phạm vi rollback đã được đảo/khôi phục và xác minh |
| SUPERSEDED | Run cũ được thay thế bởi run/phiên bản mới; vẫn giữ lịch sử |

Không chuyển FAILED thành ACCEPTED chỉ vì job đã chạy xong ở attempt sau. Phải có bằng chứng đối soát và quyết định chấp nhận.

### 4.2. Trạng thái batch tham khảo

- CREATED: batch đã được tạo và gán phạm vi.
- EXTRACTED: dữ liệu nguồn đã được lấy.
- STAGED: dữ liệu được lưu ở vùng staging.
- VALIDATED: kiểm tra cấu trúc, quy tắc và tham chiếu đạt hoặc đã phân loại lỗi.
- LOADING: đang nạp vào đích.
- PARTIAL: một phần bản ghi đã commit, phần khác lỗi/chờ.
- LOADED: tất cả bản ghi thuộc phạm vi đã nạp theo quy tắc.
- RECONCILED: đối soát đạt.
- ACCEPTED: người có thẩm quyền chấp nhận.
- FAILED: không thể tiếp tục.
- ROLLBACK_PENDING / ROLLED_BACK: đang hoặc đã đảo trong phạm vi.
- SUPERSEDED: batch cũ được thay thế bằng phiên bản mới.

Có thể dùng tên trạng thái khác, nhưng cần định nghĩa chuyển trạng thái hợp lệ, ai được thay đổi và điều kiện đi kèm.

### 4.3. State machine minh họa

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> EXTRACTED
    EXTRACTED --> STAGED
    STAGED --> VALIDATED
    VALIDATED --> LOADING
    LOADING --> PARTIAL
    LOADING --> LOADED
    PARTIAL --> LOADING: Retry eligible records
    PARTIAL --> FAILED: Stop / unresolved errors
    LOADED --> RECONCILED
    RECONCILED --> ACCEPTED
    RECONCILED --> FAILED: Reconciliation mismatch
    FAILED --> LOADING: Approved rerun
    LOADED --> ROLLBACK_PENDING: Approved rollback
    PARTIAL --> ROLLBACK_PENDING: Approved rollback
    ROLLBACK_PENDING --> ROLLED_BACK
    ACCEPTED --> [*]
    ROLLED_BACK --> [*]
~~~

Sơ đồ là mô hình khái niệm. Trong triển khai thực tế, phải lưu trạng thái ở cấp run, batch và record; một run có thể có batch ACCEPTED và batch PARTIAL. Không dùng một trạng thái tổng để che khuất bản ghi lỗi.

## 5. Batch manifest: định danh và mô tả lần nạp

Mỗi batch cần một manifest hoặc control record đủ để xác định chính xác dữ liệu, quy tắc và môi trường đã sử dụng.

Các trường thường cần:

| Trường | Ý nghĩa |
|---|---|
| migration_id | Định danh chiến dịch migration |
| run_id | Định danh lần chạy tổng thể |
| batch_id | Định danh batch ổn định trong run |
| attempt_id | Định danh lần thực thi cụ thể |
| entity | Loại dữ liệu đang nạp |
| source_system | Hệ thống/file nguồn |
| source_snapshot_id | Snapshot hoặc watermark nguồn |
| source_file_name/reference | Tên hoặc tham chiếu file; không lưu file nhạy cảm ở nơi không bảo vệ |
| source_checksum | Hash/checksum để xác minh nội dung nguồn không đổi |
| mapping_version | Phiên bản mapping/transform |
| target_environment | Môi trường đích |
| target_schema_version | Phiên bản schema hoặc cấu trúc đích |
| batch_scope | Phạm vi khóa/ngày/pháp nhân/kho |
| expected_count | Số bản ghi dự kiến |
| loaded_count | Số bản ghi đã commit |
| rejected_count | Số bản ghi bị từ chối |
| skipped_count | Số bản ghi được bỏ qua theo quy tắc |
| checkpoint | Vị trí tiếp tục xử lý |
| started_at / completed_at | Thời điểm và timezone |
| status | Trạng thái run/batch |
| owner / operator | Người chịu trách nhiệm và người thực hiện |
| approval/change_id | Phê duyệt và change record |
| reconciliation_id | Tham chiếu kết quả đối soát |

### 5.1. Manifest ví dụ

~~~yaml
migration_id: ERP-CUTOVER-2026-01
run_id: RUN-2026-12-15-001
batch_id: INV-WH01-OPENING-0002
attempt_id: ATTEMPT-02
entity: opening_inventory
source:
  system: LEGACY_WMS
  snapshot_id: WMS-SNAPSHOT-2026-12-14T220000+07
  file_reference: secure://migration/inventory/wh01/batch-0002.csv
  checksum: SHA256_CHECKSUM
target:
  environment: ERP_PRODUCTION
  schema_version: ERP_SCHEMA_7
scope:
  legal_entity: E1
  warehouse: WH-01
  source_key_range: INV-000501..INV-001000
mapping_version: MAP-INVENTORY-1.3
expected_count: 500
loaded_count: 0
rejected_count: 0
skipped_count: 0
checkpoint: START
status: VALIDATED
operator: MIGRATION_SERVICE
approval_id: CHG-ERP-0042
reconciliation_id: null
~~~

Đây là ví dụ cấu trúc, không phải cấu hình dùng trực tiếp. Checksum phải được tính trên đúng nội dung file/snapshot đã xác định. Không ghi credential, token, thông tin kết nối có mật khẩu hoặc dữ liệu nhạy cảm vào manifest.

### 5.2. Tách run, batch và attempt

- **run_id** nhận diện một lần chạy tổng thể.
- **batch_id** nhận diện một phạm vi dữ liệu trong run.
- **attempt_id** nhận diện lần thực thi batch đó.
- **record_key** nhận diện bản ghi nguồn cụ thể.
- **event_id/correlation_id** nhận diện thông điệp hoặc hành động liên hệ thống.

Khi retry, tạo attempt mới hoặc tăng số attempt, nhưng không tạo batch mới cho cùng một phạm vi chỉ để tránh nhìn thấy lịch sử lỗi. Nếu thay đổi mapping hoặc dữ liệu nguồn làm thay đổi nội dung, phải tạo version/run/batch mới theo quy tắc để giữ khả năng tái hiện.

## 6. Idempotency: nền tảng của chạy lại an toàn

Một thao tác là **idempotent** nếu thực hiện nhiều lần với cùng khóa và cùng ý nghĩa không làm phát sinh thêm tác động ngoài mong đợi. Với migration, chạy lại một batch không được tạo thêm bản ghi trùng hoặc cộng số dư/tồn nhiều lần.

### 6.1. Khóa chống trùng

Một khóa idempotency có thể được tạo từ:

- Nguồn hệ thống.
- Loại entity.
- Khóa chính bản ghi nguồn.
- Phiên bản hoặc snapshot nguồn khi cần phân biệt thay đổi.
- Phạm vi pháp nhân/tenant nếu khóa nguồn không duy nhất toàn hệ thống.

Ví dụ khái niệm:

\[
IdempotencyKey=SourceSystem+Entity+SourcePrimaryKey+SourceVersion
\]

Cần xác định khóa có ổn định qua các lần chạy và có phản ánh đúng một bản ghi nghiệp vụ hay không. Không dùng số dòng trong CSV làm khóa duy nhất nếu thứ tự dòng có thể thay đổi.

### 6.2. Upsert và insert-only

| Chiến lược | Hành vi | Khi phù hợp | Rủi ro |
|---|---|---|---|
| INSERT only | Chỉ tạo mới; nếu khóa đã tồn tại thì báo trùng hoặc bỏ qua theo quy tắc | Nạp dữ liệu mới, chứng từ cần giữ nguyên lịch sử | Retry có thể lỗi nếu không nhận diện bản ghi đã nạp |
| UPSERT | Có thì cập nhật, chưa có thì tạo | Đồng bộ master data có quy tắc cập nhật rõ | Có thể ghi đè thay đổi phát sinh ở đích sau lần nạp đầu |
| MERGE theo version | Chỉ cập nhật khi version nguồn mới hơn hoặc điều kiện được phép | Đồng bộ dữ liệu có thứ tự thay đổi | Cần quản lý version và xung đột |
| Append event | Thêm sự kiện mới, không sửa lịch sử | Event log hoặc giao dịch phát sinh mới | Phải có event ID chống phát lại trùng |

Không mặc định dùng UPSERT cho mọi entity. Với danh mục khách hàng có thể cập nhật một số trường theo quy tắc; với phiếu nhận hàng, bút toán hoặc giao dịch tồn kho, chạy lại thường không được tạo thêm một giao dịch mới. Cần thiết kế dựa trên ý nghĩa nghiệp vụ và trạng thái bản ghi đích.

### 6.3. Idempotency ở nhiều tầng

Cần xem xét:

- **File/batch:** checksum và batch scope để tránh nạp nhầm cùng file như một batch mới.
- **Record:** unique migration key hoặc external ID ở bản ghi đích.
- **API/message:** idempotency key/event ID để hệ thống nhận không tạo trùng.
- **Business transaction:** kiểm tra chứng từ đã ghi sổ/đã thực hiện chưa trước khi chạy lại.
- **Side effect:** email, thông báo, workflow, tồn kho, công nợ và tích hợp không bị kích hoạt lặp.

Chỉ có unique constraint ở database chưa đủ nếu một request retry tạo thêm side effect trước khi phát hiện bản ghi đã tồn tại.

### 6.4. Không giả định exactly-once

Trong môi trường phân tán, có thể xảy ra trường hợp đích đã commit nhưng nguồn gửi không nhận được phản hồi. Hệ thống gửi không biết chắc kết quả. Thiết kế thường phải chấp nhận at-least-once delivery và dùng idempotency, deduplication, query trạng thái và reconciliation để đạt kết quả nghiệp vụ một lần.

Nếu nền tảng tuyên bố hỗ trợ exactly-once trong một phạm vi cụ thể, vẫn cần hiểu ranh giới bảo đảm: transaction nào, message broker nào, database nào và side effect bên ngoài nào nằm ngoài phạm vi.

## 7. Checkpoint và ranh giới commit

**Checkpoint** ghi nhận tiến độ đã xử lý tới đâu để có thể tiếp tục mà không lặp hoặc bỏ sót dữ liệu.

### 7.1. Checkpoint có thể dựa trên gì?

- Khóa bản ghi cuối cùng đã xử lý theo thứ tự ổn định.
- Offset/partition của message hoặc stream.
- Source watermark theo thời gian cập nhật.
- Batch/partition ID đã commit.
- Record status trong bảng kiểm soát migration.
- Transaction ID hoặc checkpoint token do nền tảng cung cấp.

Checkpoint phải được ghi **cùng ranh giới commit hoặc sau khi xác nhận commit thành công**. Nếu cập nhật checkpoint trước khi dữ liệu đích commit, hệ thống có thể bỏ qua bản ghi chưa được nạp. Nếu commit dữ liệu nhưng không ghi checkpoint, chạy lại có thể lặp; khi đó idempotency vẫn phải bảo vệ.

### 7.2. Batch atomicity và per-record commit

Có hai chiến lược phổ biến:

**Atomic batch:** toàn bộ batch thành công hoặc toàn bộ rollback. Phù hợp khi nhóm dữ liệu nhỏ, cần tính toàn vẹn cùng nhau và nền tảng hỗ trợ transaction đủ lớn. Nhược điểm là một lỗi có thể khiến phải xử lý lại toàn batch; transaction dài có thể ảnh hưởng hiệu năng.

**Per-record hoặc micro-batch commit:** mỗi bản ghi/nhóm nhỏ được commit độc lập, có trạng thái và checkpoint. Phù hợp dữ liệu lớn, cho phép tiếp tục phần lỗi; nhưng phải quản lý partial state, dependency và đối soát kỹ hơn.

| Tiêu chí | Atomic batch | Per-record/micro-batch |
|---|---|---|
| Ranh giới commit | Toàn batch | Từng record hoặc nhóm nhỏ |
| Khi lỗi giữa chừng | Rollback cả batch nếu transaction còn bảo đảm | Giữ phần đã commit, đánh dấu phần còn lại |
| Chạy lại | Thường chạy lại batch sau rollback | Chạy lại record chưa thành công hoặc chưa rõ |
| Độ phức tạp đối soát | Có thể đơn giản hơn nếu rollback hoàn toàn | Cần theo dõi từng record và partial state |
| Phù hợp | Nhóm nhỏ, phụ thuộc chặt | Dữ liệu lớn, xử lý theo partition |

Không chọn atomic chỉ vì muốn “sạch” nếu transaction vượt giới hạn database. Không chọn per-record nếu các dòng cần cùng thành công để bảo đảm nghiệp vụ mà chưa có cơ chế hoàn tất/bù trừ.

## 8. Phân loại lỗi trước khi quyết định retry

Không phải mọi lỗi đều nên retry. Retry lỗi không thể khắc phục bằng cách gửi lại sẽ tạo tải, lặp log và có thể làm hỏng thêm dữ liệu.

| Nhóm lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| **Transient** | Timeout, lỗi mạng tạm thời, HTTP 429/503, database deadlock có thể retry | Retry có backoff, giới hạn số lần và kiểm tra idempotency |
| **Data validation** | Thiếu mã hàng, UOM không ánh xạ, ngày sai định dạng | Đưa vào quarantine/reject, sửa dữ liệu hoặc mapping rồi rerun phần liên quan |
| **Reference/dependency** | Customer chưa được nạp, warehouse chưa tồn tại | Chờ dependency, nạp đúng thứ tự rồi chạy lại |
| **Configuration** | Mapping version sai, endpoint/credential thiếu, tham số sai | Dừng batch, sửa cấu hình có change control và kiểm thử |
| **Business rule** | Chứng từ không hợp lệ, kỳ đã khóa, trạng thái nguồn không cho phép | Không retry mù; yêu cầu quyết định nghiệp vụ hoặc xử lý ngoại lệ |
| **Duplicate/conflict** | Khóa đã tồn tại, bản ghi đích có thay đổi mới hơn | Đối soát nguồn/đích và áp quy tắc merge hoặc bỏ qua có bằng chứng |
| **Permanent/systemic** | Schema không tương thích, quyền thiếu, payload vượt giới hạn cố định | Dừng, điều tra nguyên nhân gốc; không lặp liên tục |
| **Unknown outcome** | Timeout sau khi gửi, không rõ đích đã commit hay chưa | Tra trạng thái theo idempotency key/correlation ID và đối soát trước khi retry |

### 8.1. Retry có backoff và giới hạn

Với lỗi tạm thời, có thể dùng exponential backoff:

\[
Delay_n=\min(Delay_{\max},Delay_0\times2^n)+Jitter
\]

Trong đó \(Delay_0\) là thời gian chờ ban đầu, \(n\) là số lần retry và Jitter giúp tránh nhiều worker retry cùng lúc. Cần đặt giới hạn số lần và thời gian tổng; sau đó chuyển sang trạng thái cần xử lý thay vì retry vô hạn.

Giá trị thời gian và số lần retry phải dựa trên giới hạn API, timeout, SLA và đặc tính hệ thống. Không dùng một cấu hình chung cho tất cả tích hợp.

### 8.2. Quarantine và dead-letter

Bản ghi không thể xử lý nên được đưa vào vùng cách ly với:

- Record key và source reference.
- Batch/run/attempt ID.
- Mã lỗi và mô tả đã loại thông tin nhạy cảm.
- Trường hoặc quy tắc thất bại.
- Thời điểm, số lần thử và trạng thái.
- Người/nhóm chịu trách nhiệm.
- Cách sửa, quyết định và lần chạy lại liên quan.

Không sửa âm thầm dữ liệu nguồn trong file lỗi rồi chạy lại mà không lưu phiên bản. Cần giữ bản gốc, bản đã sửa, lý do và người phê duyệt.

## 9. Quy trình rerun theo từng tình huống

### 9.1. Rerun batch đã rollback hoàn toàn

Nếu batch dùng atomic transaction và xác nhận toàn bộ tác động đã rollback:

1. Giữ nguyên attempt lỗi và log.
2. Xác nhận không còn bản ghi/side effect từ attempt đó ở đích hoặc hệ thống liên quan.
3. Sửa nguyên nhân gốc.
4. Tạo attempt mới gắn cùng batch hoặc run mới theo chính sách.
5. Xác nhận checksum/snapshot và mapping version.
6. Chạy lại theo đúng scope.
7. Đối soát và ghi kết quả.

### 9.2. Rerun phần record lỗi trong batch partial

Nếu các record thành công đã commit:

1. Khóa hoặc snapshot danh sách record lỗi/chưa rõ.
2. Xác nhận record đã thành công không bị xử lý lại ngoài cơ chế idempotent.
3. Sửa dữ liệu/mapping của phần lỗi và lưu version.
4. Chạy lại đúng record/partition đủ điều kiện.
5. Ghi attempt mới và liên kết tới batch gốc.
6. Đối soát số thành công, lỗi, bỏ qua và tổng nguồn.
7. Chỉ đánh dấu batch hoàn tất khi toàn bộ scope có trạng thái được giải thích.

### 9.3. Rerun sau khi nguồn thay đổi

Nếu dữ liệu nguồn được sửa sau snapshot:

- Không thay nội dung snapshot cũ mà không lưu dấu vết.
- Xác định bản ghi nào thay đổi và vì sao.
- Tạo snapshot/version mới hoặc delta batch theo watermark.
- Xác định update có được phép ghi đè dữ liệu đích không.
- Kiểm tra các giao dịch đã phát sinh sau lần nạp trước.
- Đối soát và lưu liên kết giữa batch cũ và batch delta.

### 9.4. Rerun sau khi kết quả đích chưa rõ

Nếu request timeout sau khi gửi, không biết ERP đã commit chưa:

1. Tra cứu theo external ID/idempotency key/correlation ID.
2. Kiểm tra bản ghi đích và trạng thái nghiệp vụ.
3. Nếu đã tồn tại và đúng, ghi nhận attempt thành công mà không tạo mới.
4. Nếu không tồn tại và chắc chắn chưa commit, retry theo khóa cũ.
5. Nếu có bản ghi nhưng nội dung khác, chuyển conflict để người có thẩm quyền quyết định.
6. Nếu không thể xác minh, dừng và đối soát thủ công; không gửi lại mù.

## 10. Rollback: chọn đúng cơ chế theo trạng thái dữ liệu

Rollback cần được thiết kế trước khi nạp, nhưng quyết định thực hiện phải dựa trên trạng thái thực tế. Cần biết bản ghi đã tạo tác động ở tầng nào.

### 10.1. Các loại rollback/khôi phục

| Cơ chế | Mô tả | Khi phù hợp | Hạn chế |
|---|---|---|---|
| **Transaction rollback** | Database hủy các thay đổi chưa commit trong transaction | Lỗi xảy ra trước commit và mọi thay đổi nằm trong transaction | Không đảo được side effect bên ngoài transaction |
| **Delete/cleanup theo batch key** | Xóa bản ghi mới nạp trong phạm vi được phép, dựa trên origin key | Dữ liệu staging hoặc bản ghi chưa được sử dụng/ghi sổ | Nguy hiểm nếu bản ghi đã được người dùng sửa hoặc liên kết |
| **Restore snapshot/backup** | Khôi phục database/hệ thống về điểm trước đó | Sự cố diện rộng, có kế hoạch dừng và xử lý giao dịch sau backup | Có thể mất giao dịch hợp lệ phát sinh sau backup |
| **Compensating transaction** | Tạo giao dịch đối ứng để triệt tiêu tác động nghiệp vụ | Tồn kho, công nợ, bút toán hoặc chứng từ đã có hiệu lực | Cần quyền, kỳ, tham chiếu và đối soát; không xóa lịch sử |
| **Forward-fix** | Sửa trạng thái sai bằng một thay đổi mới được kiểm soát | Rollback gây rủi ro lớn hoặc không thể đảo sạch | Cần phân tích tác động và regression |
| **Quarantine/disable** | Cô lập batch/record hoặc dừng luồng để ngăn tác động tiếp | Chưa rõ kết quả hoặc cần điều tra | Không tự khôi phục dữ liệu đã sai |

### 10.2. Cây quyết định rollback

~~~mermaid
flowchart TD
    A["Phát hiện batch lỗi hoặc sai đối soát"] --> B{"Đã commit vào ERP chưa?"}
    B -- "Chưa" --> C["Dừng attempt và rollback transaction/staging"]
    B -- "Đã commit" --> D{"Dữ liệu đã tạo tác động nghiệp vụ hoặc được sử dụng?"}
    D -- "Chưa" --> E["Đánh giá cleanup theo batch key và approval"]
    D -- "Có" --> F{"Có thể đảo bằng chứng từ đối ứng?"}
    F -- "Có" --> G["Tạo compensating transaction và đối soát"]
    F -- "Không" --> H["Đánh giá restore hoặc forward-fix"]
    C --> I["Xác minh trạng thái và lưu audit"]
    E --> I
    G --> I
    H --> I
    I --> J["Quyết định rerun/giữ/dừng theo thẩm quyền"]
~~~

### 10.3. Trước khi xóa hoặc cleanup batch

Phải xác minh:

- Batch có đúng là dữ liệu do migration tạo không?
- Bản ghi có origin key hoặc batch reference rõ không?
- Bản ghi đã được người dùng cập nhật sau nạp chưa?
- Có chứng từ downstream, quan hệ, bút toán, tồn kho hoặc thông điệp đã gửi không?
- Có batch khác hoặc quy trình đang tham chiếu bản ghi không?
- Có backup/snapshot và bằng chứng đủ để phục hồi không?
- Cleanup có được chủ dữ liệu, chủ quy trình và change authority phê duyệt không?
- Có cách đối soát sau cleanup và cách xử lý dữ liệu phát sinh trong lúc dừng không?

Không dùng điều kiện xóa chỉ dựa trên ngày tạo hoặc tiền tố số chứng từ nếu các giao dịch thật cũng có thể thỏa điều kiện đó.

### 10.4. Restore có thể làm mất dữ liệu hợp lệ

Giả sử database được restore về 22:00, nhưng từ 22:00 đến 23:30 người dùng đã tạo đơn bán, nhận hàng và ghi sổ. Nếu chỉ restore mà không replay hoặc đối soát các giao dịch sau mốc backup, doanh nghiệp có thể mất dữ liệu hợp lệ. Vì vậy, kế hoạch restore cần xác định:

- Recovery point và dữ liệu bị ảnh hưởng.
- Giao dịch phát sinh sau backup.
- Cơ chế transaction log/CDC hoặc nguồn để tái dựng.
- Hệ thống ngoài đã nhận thông điệp nào.
- Cách ngăn gửi trùng khi replay.
- Người phê duyệt và tiêu chí mở lại giao dịch.

## 11. Lưu vết từng batch và từng record

Log dạng văn bản cho biết chương trình đã chạy tới đâu nhưng thường không đủ để quản lý migration. Cần có **control ledger** hoặc bảng kiểm soát lưu trạng thái có cấu trúc.

### 11.1. Batch control record

Một bản ghi batch có thể chứa:

- migration_id, run_id, batch_id, attempt_id.
- entity, source, target, scope.
- source snapshot/checksum và mapping version.
- expected_count, staged_count, valid_count.
- loaded_count, rejected_count, skipped_count, unknown_count.
- checkpoint, trạng thái và thời điểm.
- người thực hiện, owner, approval/change ID.
- reconciliation result và sign-off reference.

### 11.2. Record-level ledger

Với từng bản ghi nguồn, nên lưu:

| Trường | Mục đích |
|---|---|
| source_system | Nguồn dữ liệu |
| source_entity/source_key | Loại và khóa bản ghi nguồn |
| source_version | Version hoặc thời điểm nguồn |
| migration_id/run_id/batch_id | Lần nạp liên quan |
| attempt_id | Attempt xử lý |
| target_entity/target_id | Bản ghi đích nếu đã tạo |
| idempotency_key | Khóa chống trùng |
| transform_version | Phiên bản mapping/transform |
| record_status | STAGED/VALID/LOADED/REJECTED/SKIPPED/UNKNOWN/ROLLED_BACK |
| error_code | Mã lỗi chuẩn hóa |
| error_detail_ref | Tham chiếu chi tiết lỗi được bảo vệ |
| processed_at | Thời điểm xử lý |
| actor | Service account hoặc người thực hiện |
| checksum/reference | Bằng chứng nguồn hoặc nội dung theo chính sách |

Không nhất thiết ghi toàn bộ payload nhạy cảm vào ledger. Có thể lưu khóa, hash và tham chiếu tới vùng lưu trữ bảo vệ để hạn chế lộ dữ liệu.

### 11.3. Audit log cần bất biến hoặc có bảo vệ

Với hành động trọng yếu như rerun, cleanup, rollback, thay mapping hoặc chấp nhận ngoại lệ, cần lưu:

- Ai yêu cầu, ai phê duyệt và ai thực hiện.
- Thời điểm, timezone, môi trường và release.
- Trạng thái trước/sau.
- Phạm vi batch/record bị tác động.
- Lý do, change/incident ID.
- Lệnh hoặc operation được thực hiện theo cách không lộ secret.
- Kết quả, số bản ghi, lỗi và reconciliation.
- Liên kết tới bằng chứng.

Quyền sửa/xóa audit phải được giới hạn. Nếu cần sửa dữ liệu audit sai, tạo sự kiện bổ sung hoặc cơ chế correction có dấu vết; không âm thầm viết lại lịch sử.

## 12. Đối soát trước khi chấp nhận batch

Batch chỉ nên được đánh dấu ACCEPTED khi các tiêu chí đối soát đã đạt hoặc ngoại lệ được chấp nhận đúng thẩm quyền.

### 12.1. Các lớp đối soát

1. **Count reconciliation:** số bản ghi nguồn, staging, hợp lệ, nạp thành công, từ chối và bỏ qua.
2. **Key reconciliation:** khóa nguồn có bản ghi đích tương ứng; không thiếu/trùng ngoài quy tắc.
3. **Value reconciliation:** tổng số lượng, giá trị, số dư và các chỉ tiêu kiểm soát.
4. **Relationship reconciliation:** quan hệ header-line, customer-order, item-warehouse, invoice-payment.
5. **Status reconciliation:** trạng thái chứng từ và trạng thái tích hợp phù hợp.
6. **Business reconciliation:** nghiệp vụ đầu-cuối chạy đúng, không chỉ dữ liệu đã nằm trong bảng.
7. **Security reconciliation:** owner, pháp nhân, quyền truy cập và dữ liệu nhạy cảm đúng phạm vi.

### 12.2. Công thức kiểm soát số lượng bản ghi

Với một batch không có loại trừ:

\[
N_{\text{source}}=N_{\text{loaded}}+N_{\text{rejected}}+N_{\text{skipped}}+N_{\text{unresolved}}
\]

Nếu có duplicate được nhận diện, cần quy định duplicate thuộc nhóm rejected hay skipped; không cộng trùng vào nhiều nhóm. Mỗi record phải có đúng một trạng thái cuối tại thời điểm báo cáo.

Đối với batch partial, unresolved phải bằng 0 trước khi chấp nhận hoặc phải có quyết định ngoại lệ được phê duyệt và ghi rõ ảnh hưởng.

### 12.3. Đối soát số lượng và giá trị

Ví dụ tồn kho:

\[
Q_{\text{đích}}=\sum Q_{\text{đã nạp hợp lệ theo khóa kiểm soát}}
\]

So sánh theo các chiều phù hợp: pháp nhân × kho × vị trí × mã hàng × lot/serial × trạng thái tồn × UOM. Tổng toàn công ty khớp chưa đủ nếu một kho bị thiếu và kho khác bị thừa.

Ví dụ số dư kế toán cần đối soát theo pháp nhân, tài khoản, tiền tệ, kỳ và chiều phân tích. Không chỉ so tổng debit/credit toàn hệ thống vì sai lệch giữa hai tài khoản có thể triệt tiêu ở tổng chung.

### 12.4. Ngoại lệ được chấp nhận

Nếu một số record không thể nạp trước cutover:

- Có danh sách record/giá trị cụ thể.
- Có lý do và ảnh hưởng nghiệp vụ.
- Có owner và hạn xử lý.
- Có cách xử lý thủ công hoặc kiểm soát bù trừ.
- Có người có thẩm quyền chấp nhận.
- Không che giấu ngoại lệ trong tỷ lệ thành công tổng thể.

Không dùng “99,9% thành công” làm lý do bỏ qua một record có giá trị lớn hoặc ảnh hưởng kiểm soát trọng yếu.

## 13. Ví dụ xuyên suốt: batch nạp tồn kho đầu kỳ có lỗi một phần

**Tình huống giả định:** Doanh nghiệp chuyển tồn kho đầu kỳ từ hệ thống WMS cũ sang ERP. Batch WH-01 có ba dòng:

| Source key | Mã hàng | Kho | UOM nguồn | Số lượng | Mapping UOM |
|---|---|---|---|---:|---|
| INV-501 | SKU-A | WH-01 | EA | 120 | EA → PCS |
| INV-502 | SKU-B | WH-01 | EA | 40 | EA → PCS |
| INV-503 | SKU-C | WH-01 | BOX | 15 | Chưa có mapping |

Chính sách giả định:
- Chỉ nạp tồn kho khi mã hàng, kho, UOM và trạng thái tồn hợp lệ.
- Một record lỗi không được làm thay đổi số lượng của record khác.
- Batch cho phép commit theo record và theo dõi partial state.
- Mỗi record có source key ổn định và idempotency key.
- Không cho phép người dùng xuất/điều chuyển tồn trong thời gian nạp và đối soát batch này.

### 13.1. Attempt đầu tiên

Kết quả:

| Source key | Kết quả | Lý do |
|---|---|---|
| INV-501 | LOADED | UOM được ánh xạ, số lượng quy đổi hợp lệ |
| INV-502 | LOADED | UOM được ánh xạ, số lượng quy đổi hợp lệ |
| INV-503 | REJECTED | Chưa có mapping BOX |

Control record:

- Expected: 3.
- Loaded: 2.
- Rejected: 1.
- Unresolved: 1.
- Batch status: PARTIAL.
- Checkpoint: đã xử lý tới INV-503.
- Attempt: ATTEMPT-01.

Không được đánh dấu batch thành công chỉ vì hai dòng đầu đã nạp. Cũng không được chạy lại cả ba dòng theo kiểu insert mới mà không có idempotency.

### 13.2. Sửa nguyên nhân và chạy lại

Data steward xác nhận quy đổi **1 BOX = 12 PCS** cho SKU-C theo dữ liệu chủ và đơn vị tính được phê duyệt. Mapping được cập nhật thành version MAP-UOM-1.1, có người duyệt và hiệu lực rõ.

Trước khi retry:

1. Giữ lại attempt 1 và lỗi gốc.
2. Xác nhận INV-501 và INV-502 đã tồn tại ở đích với migration key đúng.
3. Xác nhận chưa có giao dịch downstream sử dụng các dòng này.
4. Chỉ chọn INV-503 làm tập retry.
5. Dùng idempotency key ổn định cho source record, gắn attempt mới và mapping version mới.
6. Chạy nạp và đối soát.

Kết quả INV-503:

\[
15\ BOX\times12\ PCS/BOX=180\ PCS
\]

Sau attempt 2:

| Source key | Số lượng đích | Trạng thái cuối |
|---|---:|---|
| INV-501 | 120 PCS | LOADED |
| INV-502 | 40 PCS | LOADED |
| INV-503 | 180 PCS | LOADED |

Tổng số lượng:

\[
120+40+180=340\ PCS
\]

Batch có 3 record nguồn, 3 record đích, không trùng source key và không còn record unresolved. Chủ kho xác nhận số lượng theo mã hàng/kho/UOM; batch mới được chuyển RECONCILED rồi ACCEPTED.

### 13.3. Nếu đã nạp nhầm 1 BOX thành 1 PCS thì sao?

Giả sử INV-503 đã được nạp nhầm 15 PCS và sau đó phát hiện mapping sai. Không chỉ sửa mapping rồi rerun vì record đích đã tồn tại. Cần:

- Xác định 15 PCS đã được sử dụng hoặc điều chuyển chưa.
- Nếu chưa phát sinh tác động và chính sách cho phép, cleanup record theo migration key có phê duyệt, rồi nạp lại 180 PCS.
- Nếu đã phát sinh giao dịch kho, dùng phiếu điều chỉnh/đảo có tham chiếu và kiểm kê/đối soát theo quy trình.
- Giữ nguyên bản ghi lỗi, attempt, quyết định và chứng từ bù.
- Không xóa audit hoặc thay đổi lịch sử để làm như dữ liệu ban đầu luôn đúng.

## 14. Xử lý dependency giữa các batch

Dữ liệu ERP thường có thứ tự nạp. Ví dụ:

- Pháp nhân, chi nhánh, kho và đơn vị tính trước hàng hóa/tồn kho.
- Khách hàng/nhà cung cấp trước đơn hàng và hóa đơn.
- Chart of accounts, kỳ kế toán và dimension trước số dư.
- Đơn mua/đơn bán trước các chứng từ nhận/giao còn mở.
- Header trước line nếu nền tảng yêu cầu; hoặc nạp theo aggregate trong cùng transaction.
- Danh mục mã trạng thái và mapping trước thông điệp tích hợp.

### 14.1. Dependency graph

~~~mermaid
flowchart TD
    A["Tổ chức, pháp nhân, kho, UOM"] --> B["Danh mục hàng hóa và đối tác"]
    B --> C["Tồn kho đầu kỳ"]
    A --> D["Chart of accounts, kỳ, dimension"]
    D --> E["Số dư tài chính đầu kỳ"]
    B --> F["Đơn mua/đơn bán còn mở"]
    F --> G["Phiếu nhận/giao và hóa đơn còn mở theo phạm vi"]
    C --> H["Đối soát nghiệp vụ và tồn kho"]
    E --> I["Đối soát số dư"]
    G --> J["Kiểm thử quy trình đầu-cuối"]
    H --> K["Go/no-go dữ liệu"]
    I --> K
    J --> K
~~~

### 14.2. Khi dependency chưa sẵn sàng

Không nên retry vô hạn một batch chỉ vì bản ghi tham chiếu chưa tồn tại. Có thể:

- Đưa record vào WAITING_DEPENDENCY.
- Ghi rõ entity/key còn thiếu.
- Chặn batch phụ thuộc ở trạng thái chờ.
- Nạp dependency theo thứ tự.
- Chạy lại phần record đủ điều kiện.
- Đối soát lại liên kết sau khi hoàn tất.

Nếu dependency không thể giải quyết trước cutover, phải đánh giá tác động, phương án thủ công và quyết định chấp nhận ngoại lệ ở đúng cấp.

## 15. Quy trình vận hành migration có kiểm soát

### 15.1. Trước khi chạy

- Chốt scope, snapshot nguồn và checksum.
- Khóa version mapping/transform và schema đích.
- Kiểm tra dependency, master data, UOM, currency, timezone và kỳ.
- Chạy validation/pre-load report.
- Xác định batch size, transaction boundary và checkpoint.
- Kiểm tra idempotency, unique key và cơ chế chống side effect lặp.
- Xác nhận quyền, tài khoản dịch vụ, vùng staging và bảo vệ file.
- Xác định expected count, tổng kiểm soát và tiêu chí reconciliation.
- Phê duyệt change/cutover, người chạy, người giám sát và điều kiện dừng.
- Xác nhận backup/restore hoặc phương án bù đã được kiểm chứng.

### 15.2. Trong khi chạy

- Tạo run/batch/attempt ID trước khi thực thi.
- Ghi trạng thái từng bước và checkpoint.
- Theo dõi số đọc, hợp lệ, nạp, từ chối, bỏ qua và chưa rõ.
- Kiểm tra lỗi theo nhóm; không retry mù.
- Tạm dừng khi phát hiện sai mapping diện rộng, trùng khóa hoặc sai tổng kiểm soát.
- Giữ log, snapshot và file lỗi ở vùng bảo vệ.
- Không cho phép quy trình nghiệp vụ sử dụng dữ liệu partial khi chưa được chấp thuận.

### 15.3. Sau khi chạy

- Đối soát count, key, value, relationship và trạng thái.
- Kiểm tra giao dịch đầu-cuối trên dữ liệu đại diện.
- Đánh giá bản ghi rejected/unknown và ngoại lệ.
- Đối chiếu log với control ledger.
- Ghi quyết định ACCEPTED/FAILED/ROLLBACK_PENDING.
- Lưu sign-off của chủ dữ liệu và chủ quy trình.
- Khóa batch đã chấp nhận để tránh rerun ngoài kế hoạch.
- Chuyển file lỗi và dữ liệu staging sang trạng thái lưu trữ/xóa theo chính sách.

## 16. Cửa sổ cutover và kiểm soát chạy lại

Trong cutover, thời gian thường hạn chế và nhiều hệ thống phải đồng bộ theo trình tự. Rerun không được làm thay đổi kết quả của batch đã ký nếu không có change/approval mới.

Một kế hoạch cutover nên quy định:

- Thời điểm freeze giao dịch ở hệ thống nguồn.
- Snapshot cuối và cách ghi nhận giao dịch phát sinh sau snapshot.
- Batch full load và delta/CDC theo watermark.
- Thứ tự dependency và thời gian dự kiến.
- Checkpoint và điều kiện tiếp tục/dừng.
- Mốc reconciliation và người ký.
- Hạn chót quyết định go/no-go.
- Phương án xử lý khi một batch không đạt.
- Cách replay delta mà không tạo trùng.
- Quy trình mở lại giao dịch ở hệ thống nguồn/đích và đối soát phần phát sinh.

### 16.1. Không chạy song song hai attempt trên cùng scope nếu chưa thiết kế

Hai attempt cùng nạp một phạm vi có thể tranh chấp khóa, ghi đè, tạo duplicate hoặc checkpoint sai. Cần lock theo batch scope, lease/owner hoặc cơ chế điều phối tương đương. Nếu chạy song song nhiều partition, phải bảo đảm partition không chồng lấn và các dependency được kiểm soát.

### 16.2. Khi phải dừng cutover

Nếu một batch trọng yếu không đối soát được:

- Dừng các batch phụ thuộc.
- Giữ nguyên nguồn và snapshot đã chốt.
- Ghi trạng thái và checkpoint cuối cùng.
- Đánh giá khả năng sửa và rerun trong cửa sổ còn lại.
- Nếu không đạt, kích hoạt phương án rollback/hoãn go-live theo quyết định đã phê duyệt.
- Không đánh dấu dữ liệu đạt để kịp lịch nếu chưa có bằng chứng.

## 17. Tiêu chí chấp nhận và bộ kiểm thử

Một cơ chế migration chỉ nên nghiệm thu khi chứng minh được chạy lại, rollback và audit hoạt động đúng trong cả trường hợp thành công lẫn thất bại.

### 17.1. Tiêu chí chấp nhận tham khảo

| Mã | Tiêu chí | Bằng chứng |
|---|---|---|
| AC-MIG-01 | Mỗi run/batch/attempt có ID duy nhất và manifest xác định được nguồn, scope, mapping version, môi trường | Manifest và control ledger |
| AC-MIG-02 | Retry cùng record không tạo bản ghi hoặc side effect trùng | Test chạy lại và đối soát target |
| AC-MIG-03 | Checkpoint chỉ tiến sau commit đã xác nhận | Log/checkpoint và kiểm thử dừng giữa chừng |
| AC-MIG-04 | Partial batch thể hiện chính xác loaded/rejected/unresolved | Record-level ledger và batch summary |
| AC-MIG-05 | Lỗi transient được retry có giới hạn; lỗi dữ liệu vào quarantine | Retry log và reject report |
| AC-MIG-06 | Kết quả unknown được tra cứu/đối soát trước khi gửi lại | Correlation ID và trạng thái đích |
| AC-MIG-07 | Rollback chỉ tác động đúng scope, không xóa giao dịch ngoài batch | Dry-run, approval và reconciliation |
| AC-MIG-08 | Dữ liệu đã có tác động nghiệp vụ được đảo/điều chỉnh theo quy trình được duyệt | Chứng từ bù và audit |
| AC-MIG-09 | Mỗi record truy ngược được từ nguồn đến đích và attempt | Record ledger |
| AC-MIG-10 | Tổng nguồn = loaded + rejected + skipped + unresolved theo định nghĩa không chồng lấn | Báo cáo count reconciliation |
| AC-MIG-11 | Tổng số lượng/giá trị và quan hệ được đối soát theo đúng chiều nghiệp vụ | Biên bản reconciliation |
| AC-MIG-12 | Chỉ batch đạt hoặc có ngoại lệ được phê duyệt mới chuyển ACCEPTED | Sign-off và approval record |

### 17.2. Bộ test cần có

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| TC-MIG-01 | Nạp batch hợp lệ lần đầu | Tất cả record được nạp, count/value khớp |
| TC-MIG-02 | Chạy lại cùng batch sau khi thành công | Không tạo bản ghi hoặc side effect trùng |
| TC-MIG-03 | Dừng job sau khi một phần record đã commit | Batch thành PARTIAL, checkpoint và record status chính xác |
| TC-MIG-04 | Retry chỉ các record lỗi sau khi sửa mapping | Record đã thành công không bị nạp lại; record lỗi được xử lý |
| TC-MIG-05 | Timeout sau khi đích đã commit nhưng phản hồi thất lạc | Tra cứu theo idempotency key; không tạo bản ghi thứ hai |
| TC-MIG-06 | Hai worker cùng yêu cầu xử lý một batch | Lock/unique/idempotency ngăn xử lý trùng |
| TC-MIG-07 | Lỗi dữ liệu UOM hoặc tham chiếu | Record vào quarantine, có mã lỗi và owner |
| TC-MIG-08 | Rollback batch chưa phát sinh tác động nghiệp vụ | Chỉ dữ liệu đúng batch bị cleanup/đảo, đối soát đạt |
| TC-MIG-09 | Batch đã cập nhật tồn và đã có giao dịch xuất tiếp | Không xóa tùy tiện; dùng phương án bù/forward-fix được phê duyệt |
| TC-MIG-10 | Restore backup về thời điểm trước giao dịch phát sinh sau backup | Xác định/replay/đối soát giao dịch sau mốc; không mất dữ liệu hợp lệ |
| TC-MIG-11 | Checkpoint bị lỗi hoặc bị lùi | Phát hiện, đối chiếu ledger và không bỏ sót/nhân đôi |
| TC-MIG-12 | Batch có dependency chưa nạp | Chuyển WAITING_DEPENDENCY, không retry vô hạn |
| TC-MIG-13 | Manifest mapping version thay đổi giữa hai attempt | Có version/run/approval rõ và tái hiện được kết quả |
| TC-MIG-14 | Người không có quyền yêu cầu rollback hoặc sửa ledger | Bị từ chối và hành động bị audit |

### 17.3. Bằng chứng nghiệm thu

- Manifest, snapshot ID/checksum và mapping version.
- Run/batch/attempt control records.
- Record-level ledger và reject/quarantine report.
- Checkpoint trước/sau từng attempt.
- Retry log, idempotency key và correlation ID.
- Rollback plan, approval và kết quả diễn tập.
- Reconciliation count/key/value/relationship/status.
- Chứng từ bù/đảo nếu có.
- Biên bản sign-off của data owner, process owner, IT và quản lý cutover.
- Danh sách ngoại lệ còn mở, owner, deadline và quyết định go/no-go.

## 18. Bài tập thực hành: xử lý batch tồn kho lỗi một phần

### Đề bài

Một doanh nghiệp nạp dữ liệu tồn kho đầu kỳ cho kho WH-02. Batch có bốn record:

| Source key | Mã hàng | UOM nguồn | Số lượng nguồn | Kết quả attempt 1 |
|---|---|---|---:|---|
| STK-701 | SKU-A | EA | 100 | Đã nạp |
| STK-702 | SKU-B | EA | 60 | Đã nạp |
| STK-703 | SKU-C | BOX | 12 | Bị từ chối do thiếu mapping |
| STK-704 | SKU-D | EA | 25 | Đã nạp |

Thiết kế migration sử dụng per-record commit, record key ổn định theo source system + entity + source key, và batch ledger. Sau khi attempt 1 kết thúc:

- Expected: 4.
- Loaded: 3.
- Rejected: 1.
- Unresolved: 1.
- Batch status: PARTIAL.

Data owner xác nhận quy đổi cho SKU-C là **1 BOX = 10 EA**. Trước khi retry, đội dự án xác minh ba record đã nạp chưa được sử dụng bởi giao dịch nghiệp vụ nào. Không có thay đổi nguồn cho ba record đó.

**Yêu cầu:**

1. Tính số lượng SKU-C phải nạp sau khi sửa mapping.
2. Nêu những thông tin cần giữ lại của attempt 1.
3. Xác định tập record được retry và khóa idempotency cần giữ.
4. Tính tổng số lượng sau khi batch hoàn tất.
5. Nêu điều kiện để chuyển batch từ PARTIAL sang RECONCILED rồi ACCEPTED.
6. Giải thích cách xử lý nếu phát hiện SKU-A đã được xuất kho sau attempt 1.

### Tự đối chiếu

Số lượng SKU-C sau quy đổi:

\[
12\ BOX\times10\ EA/BOX=120\ EA
\]

Chỉ retry record **STK-703** sau khi mapping version mới được phê duyệt. Giữ nguyên attempt 1, lỗi thiếu mapping, source snapshot/checksum, batch ID, record key và kết quả ba record đã nạp. Attempt 2 có ID mới, ghi mapping version mới và tham chiếu attempt trước.

Tổng số lượng sau khi nạp đủ:

\[
100+60+120+25=305\ EA
\]

Đối soát cần xác nhận:
- 4 source records có trạng thái cuối được giải thích.
- 4 target records tương ứng, không trùng source key/idempotency key.
- Số lượng theo SKU/kho/UOM đúng.
- Không có record unresolved hoặc ngoại lệ đã được phê duyệt rõ.
- Ledger, checkpoint và reconciliation report khớp.
- Data owner và chủ kho ký xác nhận.

Nếu SKU-A đã được xuất kho sau attempt 1, không xóa dòng tồn đầu kỳ và nạp lại 100 EA. Cần truy vết giao dịch xuất, tính tồn hiện tại và xác định dữ liệu migration ban đầu có đúng hay không. Nếu cần sửa, dùng điều chỉnh/đảo theo quy trình kho, liên kết chứng từ gốc và đối soát tồn sau điều chỉnh. Việc xử lý phải có chủ kho và người có thẩm quyền phê duyệt.

## 19. Checklist vận hành chạy lại, rollback và audit batch

1. **Scope:** batch có phạm vi và khóa nguồn rõ, không chồng lấn với batch khác?
2. **Snapshot:** source snapshot/checksum/watermark đã được lưu và có thể tái hiện?
3. **Version:** mapping, transform, schema và release version được ghi nhận?
4. **Identity:** run, batch, attempt, record và correlation ID được phân biệt?
5. **Dependency:** thứ tự nạp và trạng thái dependency đã được kiểm tra?
6. **Idempotency:** retry/rerun có ngăn tạo trùng bản ghi và side effect?
7. **Commit:** ranh giới atomic/per-record/micro-batch và checkpoint được định nghĩa?
8. **Error handling:** lỗi transient, data, dependency, config và unknown outcome có cách xử lý riêng?
9. **Retry:** có backoff, giới hạn, quarantine và owner?
10. **Partial state:** số loaded/rejected/skipped/unresolved và trạng thái từng record có chính xác?
11. **Rollback:** đã xác định điều kiện cleanup, restore, compensating transaction và forward-fix?
12. **Downstream impact:** bản ghi đã được người dùng hoặc hệ thống khác sử dụng chưa?
13. **Audit:** ai yêu cầu, phê duyệt, thực hiện; khi nào; phạm vi và kết quả?
14. **Reconciliation:** count, key, value, relationship, status và nghiệp vụ đã đối soát?
15. **Security:** file nguồn, staging, log và ledger có bảo vệ dữ liệu nhạy cảm?
16. **Cutover:** có checkpoint, stop/go criteria, freeze, delta và phương án khi batch trọng yếu lỗi?
17. **Approval:** data owner/process owner/change authority đã ký đúng trách nhiệm?
18. **Closure:** batch được ACCEPTED, ROLLED_BACK hoặc SUPERSEDED có lý do và bằng chứng; không còn trạng thái mơ hồ?

## Ghi nhớ

Chạy lại migration an toàn đòi hỏi biết chính xác **batch nào, record nào, attempt nào đã commit và theo phiên bản mapping nào**. Dùng idempotency, checkpoint, ranh giới transaction và ledger để ngăn trùng/lỗi bỏ sót; phân loại lỗi trước khi retry; đối soát trước khi chấp nhận. Rollback phải xét dữ liệu đã tạo tác động hay chưa: transaction chưa commit có thể rollback kỹ thuật, dữ liệu chưa sử dụng có thể cleanup theo batch key và phê duyệt, còn giao dịch đã tác động kho/kế toán thường cần chứng từ bù hoặc forward-fix. Lưu vết xuyên suốt từ snapshot nguồn đến record đích, retry, quyết định và sign-off để mọi lần nạp đều có thể giải thích, tái hiện và kiểm toán.
