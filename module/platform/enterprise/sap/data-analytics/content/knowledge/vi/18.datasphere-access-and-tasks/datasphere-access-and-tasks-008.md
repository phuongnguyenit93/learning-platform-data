# Đặt lịch chạy với điều kiện dữ liệu nguồn sẵn sàng

> **Trọng tâm bài học:** Thiết kế và kiểm chứng hợp đồng lịch–readiness cho dữ liệu chứng từ SAP, nối từng lần tới hạn với đúng cohort, ảnh nguồn và hồ sơ đầu ra. **Nguyên tắc cốt lõi:** Đến giờ không có nghĩa nguồn đã đủ; chỉ tiếp nhận khi bằng chứng, quyền thực thi, writer và ngân sách cùng đạt, rồi kiểm riêng tính đúng và quyền công bố kết quả.

## Mục tiêu học tập

- Phân biệt năm cổng thời gian, nguồn, tiếp nhận, kết quả và công bố; chỉ ra bằng chứng riêng của từng cổng.
- Lập phiếu lịch đề xuất gồm time zone, instant UTC, owner, phạm vi và giới hạn của các checkpoint chưa được triển khai.
- Kiểm chứng readiness của HEADER, ITEM và COMPANY bằng cohort, snapshot, cutoff, số dòng và tuổi quan sát.
- Tính cửa sổ admission, thời điểm hoàn tất có dự phòng và quyết định khi writer chưa giải phóng hoặc trigger lặp.
- Đối chiếu khóa, multiplicity, payload và tổng từng currency để phát hiện cả dòng 0 và cặp bù tổng bị mất.
- Hoàn thiện hồ sơ WAIT/HOLD/PASS có lịch sử và tách kết quả fixture khỏi bằng chứng runtime, deadline và consumer.

Một lịch chạy đúng 01:30 vẫn có thể tạo ra báo cáo sai: bảng đầu chứng từ đã chốt nhưng bảng dòng chưa nhận hết bản đảo, hoặc danh mục vẫn ở ảnh hôm trước. Ngược lại, dời lịch thêm một giờ có thể làm dữ liệu muộn hơn mà vẫn không chứng minh nguồn đã đủ. Đúng giờ và sẵn sàng là hai điều kiện khác nhau.

Bài thuộc chương **Quyền và tác vụ Datasphere**, module **SAP_DATA_ANALYTICS**. Mục tiêu là thiết kế một lần chạy có thể giải trình từ chứng từ SAP tới dữ liệu được phép dùng cho báo cáo: xác định mốc nguồn, điều kiện tiếp nhận, phụ thuộc nạp–biến đổi, thời hạn và bằng chứng đọc lại. Bài không thay thế thiết kế connection, không dạy lại toàn bộ task chain và không cung cấp một bộ lập lịch cho môi trường thật.

**Giới hạn thực hành:** Tên hệ thống, object, người chịu trách nhiệm, manifest, đồng hồ và số liệu bên dưới đều là dữ liệu tổng hợp. JavaScript chỉ xử lý hằng số, mảng và thời gian trong bộ nhớ; không đợi thời gian thật, không tạo lịch, không gọi SAP, không đọc dữ liệu thật, không dùng credential và không ghi bảng. Các mục về giao diện là bản thiết kế để thẩm định, không phải xác nhận đã cấu hình hoặc được phép chạy tenant.

Sau bài này, người học cần tự giải thích được vì sao một lần đánh thức chưa được chạy, một task Completed chưa được phát hành và một lần chạy bù không được tự đổi mốc dữ liệu. Điều cần nộp là hợp đồng lịch–readiness và hồ sơ kiểm chứng, không phải một ảnh có nhãn Scheduled.

## 1. Tách bốn câu hỏi trước khi đặt giờ

### 1.1 Khi nào được đánh thức?

Lịch trả lời câu hỏi về thời gian: ngày nào, múi giờ nào, tần suất nào, khoảng ngày hiệu lực và ai sở hữu. Một thời điểm tới hạn chỉ tạo ra **ứng viên thực thi**. Nó không tự chứng minh số chứng từ đã đủ hoặc một ảnh nguồn đang còn bất biến.

SAP Datasphere có chức năng lập lịch cho các loại tác vụ tích hợp được hỗ trợ. Khi thiết kế, phải kiểm đúng loại object, quyền theo space và chủ lịch; các điều kiện cho business user hoặc technical user không được suy từ việc một người khác chạy tay thành công. [SAP: Scheduling Data Integration Tasks](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/scheduling-data-integration-tasks-7fa0762.md)

### 1.2 Dữ liệu nào đã sẵn sàng?

Readiness phải gắn với một sản phẩm và một mốc. Ví dụ: “đủ đầu chứng từ, dòng chứng từ và danh mục công ty của kỳ tháng 11, cùng snapshot C17, tới cutoff đã thống nhất”. Không dùng câu mơ hồ “S/4 đã xong” cho tất cả object.

Một bản ghi readiness cần trả lời tối thiểu:

- **Phạm vi:** hệ thống, client, ledger, công ty, kỳ và object nào.
- **Ảnh dữ liệu:** snapshot/cohort, cutoff, phiên bản quy tắc và nguồn bằng chứng.
- **Tính đầy đủ:** những object bắt buộc nào đã hoàn tất; các phần hoặc partition còn mở.
- **Khả năng tái lập:** lần đọc sau có còn nhìn đúng ảnh được xác nhận không.
- **Độ mới của bằng chứng:** ai quan sát, lúc nào, còn phù hợp với lần quyết định hiện tại không.

Từ “ready” không phải quyền tự suy từ count, timestamp lớn nhất hoặc trạng thái một task. Một nguồn có zero-change hợp lệ có thể ready dù không có timestamp chứng từ mới. Một nguồn có timestamp rất mới vẫn có thể thiếu một partition cũ.

### 1.3 Có được bắt đầu lúc này không?

Nguồn đủ chưa phải toàn bộ điều kiện tiếp nhận. Còn cần đúng cấu hình đã duyệt, quyền và consent phù hợp, không có writer xung đột, đủ ngân sách thời gian và không xử lý lại một cohort đã được chứng nhận mà chưa có yêu cầu mới.

Ví dụ, nguồn đủ vào 02:15 nhưng hợp đồng chỉ nhận trước hoặc đúng 02:10. Tự chạy vì “chỉ muộn năm phút” là thay đổi hợp đồng. Phải ghi bỏ lỡ cửa sổ và trình phương án phục hồi, không tự dời deadline.

### 1.4 Kết quả có được đưa vào báo cáo không?

Một task đã bắt đầu hợp lệ vẫn có thể nạp thiếu, ghép sai hoặc hoàn tất sau thời hạn. Cổng phát hành cần tập đích đọc lại đúng snapshot, đủ khóa, đúng payload, đúng đơn vị và đúng audience. Kết luận về scheduler, readiness, dữ liệu và công bố phải được ghi riêng.

| Cổng | Câu hỏi | Bằng chứng cần có | Không thay thế bằng |
|---|---|---|---|
| Thời gian | Có đúng lịch và múi giờ đã chốt? | Định nghĩa lịch, lần tới hạn, preview | Giờ hiển thị không có offset |
| Nguồn | Đủ các object của đúng cohort? | Manifest nguồn, trạng thái hoàn tất, đọc lại | Chỉ một task xanh hoặc MAX timestamp |
| Tiếp nhận | Có thể bắt đầu trong quyền và ngân sách? | Owner, cấu hình, writer, cửa sổ, run key | Nguồn đã ready từ hôm trước |
| Kết quả | Đích có đúng dữ liệu không? | So khóa/payload, tổng currency cùng cut | Completed hoặc số dòng tổng |
| Công bố | Consumer được phép dùng ảnh nào? | Phiên bản, audience, thời hạn, owner | Oracle trong bài đã PASS |

## 2. Hiểu đúng phần SAP hỗ trợ và phần hợp đồng tự thiết kế

### 2.1 Lịch thời gian không phải bộ cảm biến nghiệp vụ

Trong bản thiết kế này, **Simple Schedule** hoặc **Cron Expression** chỉ là cách mô tả thời điểm. Không có bước nào cho phép coi một trường tự đặt tên `SOURCE_READY=true` là một khả năng mặc định của hộp thoại lập lịch SAP.

Tài liệu Simple Schedule mô tả frequency, date range và time zone. UTC là lựa chọn mặc định; có thể dùng Region/Location và hệ thống xử lý thay đổi giờ mùa hè của vùng đã chọn. Khi áp dụng, đọc lại preview theo UTC và vùng kinh doanh, thay vì suy từ múi giờ máy người cấu hình. [SAP: Schedule a Data Integration Task (Simple Schedule)](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/schedule-a-data-integration-task-simple-schedule-7c11059.md)

Điều kiện nghiệp vụ trong bài là **đặc tả cổng lab**. Trước khi tự động hóa thật, nhóm triển khai phải chứng minh điều kiện đó được thể hiện bằng cơ chế được hỗ trợ, có quyền và có kiểm thử. Nếu mới có lịch thời gian mà chưa có cơ chế kiểm readiness, ghi rõ còn thiếu điều kiện, không quảng bá đó là “lịch chỉ chạy khi nguồn sẵn sàng”.

### 2.2 Ba thiết kế cần phân biệt

| Thiết kế | Có thể giải quyết | Phần vẫn phải chứng minh |
|---|---|---|
| Lịch cố định đánh thức một task/chain | Tạo lần ứng viên ở thời điểm đã định | Nguồn ready, ảnh nguồn, xử lý khi chưa ready |
| Chain có các task được hỗ trợ và phụ thuộc đúng | Thứ tự hoạt động nằm trong chain | Thành công kỹ thuật có đồng nghĩa đủ dữ liệu cùng cohort hay không |
| Cơ chế admission có điều kiện đã được thẩm định | Chỉ chuyển tiếp khi đủ bằng chứng theo hợp đồng | Triển khai thật, tính nguyên tử khi giữ writer, retry và giám sát |

Bài minh họa thiết kế thứ ba bằng một hàm thuần trong bộ nhớ, đồng thời chuẩn bị phiếu cho thiết kế thứ nhất. Hàm không tạo ra API, conditional task hoặc distributed lock của SAP. Không chèn một script giả vào task chain rồi coi đó là chức năng sản phẩm.

Với nguồn hoặc đối tượng mà hệ thống không cung cấp cơ chế giữ ảnh ổn định, một “cờ ready” đọc trước và một SELECT đọc sau có thể thuộc hai trạng thái khác nhau. Phải có cam kết snapshot/freeze, token hoặc phương án tương đương thực sự được hỗ trợ. Không có thì kết luận chưa chứng minh được việc đọc đúng ảnh.

### 2.3 Owner và consent là điều kiện thực thi riêng

Scheduled task chạy theo chủ lịch; việc xem được log không tự cho quyền chạy hoặc lập lịch. Consent của owner phải còn hiệu lực theo cơ chế sản phẩm và quy trình tổ chức. Tài liệu mô tả tác vụ do owner sở hữu có thể thất bại khi chưa có hoặc đã thu hồi consent. [SAP: Schedule a Data Integration Task (with Cron Expression)](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/schedule-a-data-integration-task-with-cron-expression-169ba34.md)

Trong phiếu học tập, ghi `owner/consent = cần xác minh trên runtime`, không tự điền một tài khoản kỹ thuật thật. Tài khoản dùng để kiểm báo cáo cũng không mặc nhiên là tài khoản được phép vận hành chain. Không chép token, cookie hay password vào hồ sơ.

## 3. Hợp đồng lab SCHED-08

### 3.1 Phạm vi và các mốc cố định

Nhóm tài chính muốn chuẩn bị dữ liệu chứng từ tháng 11 cho báo cáo sáng hôm sau. Mọi số ở đây chỉ phục vụ học tập. Nguồn logic là `S4_TRAIN`, client `100`, ledger `0L`, hai công ty tổng hợp `C100` và `C200`. Đích giả định là lớp chi tiết trong standard space/HANA, không phải file-space buffer.

| Thuộc tính | Giá trị lab |
|---|---|
| Cohort | `C17` |
| Snapshot nguồn bắt buộc | HEADER=`H17`, ITEM=`I17`, COMPANY=`M17` |
| Định nghĩa chain được xét | `TC08_D3` |
| Rule hợp đồng | `SCHED08_V1` |
| Scope ghi/kiểm | `SALES_NOV`: hai công ty C100/C200, kỳ 2026-11 |
| Logical run key | `C17\|TC08_D3\|SALES_NOV` |
| Grain fact | Một dòng chứng từ tại snapshot I17 |
| Khóa | system, client, ledger, company, year, document, item |
| Cutoff nguồn | 30/11/2026 23:59:59+07:00 = 30/11/2026 16:59:59Z |
| Cửa sổ admission | 01/12/2026 01:30 đến **02:10**, bao gồm hai đầu, giờ Việt Nam |
| Mốc giao consumer | Không muộn hơn 01/12/2026 02:40+07:00 |
| Ngân sách xử lý | 20 phút sau admission, cộng 5 phút dự phòng |
| Tuổi quan sát manifest tối đa | 5 phút, tại instant quyết định |
| Checkpoint thiết kế | 01:30, 01:40, 01:50, 02:00, 02:10 |
| Chưa ready tại checkpoint cuối | HOLD/bỏ lỡ cửa sổ; owner xử lý theo runbook |

**Các checkpoint không phải lịch SAP đã tạo.** Chúng là những thời điểm giả lập để kiểm một chính sách. Lựa chọn lịch thời gian đề xuất ở mục 4 cũng không tự triển khai vòng lặp thăm dò này. Muốn vận hành đủ năm checkpoint phải có thiết kế tích hợp được hỗ trợ và được phê duyệt riêng; nếu không, chỉ có lần đánh thức đã cấu hình và hồ sơ sẽ nêu phần thiếu.

Ngân sách 20+5 phút là giả định kế hoạch, không phải số đo SAP hay cam kết p95. Tại admission muộn nhất 02:10, thời điểm dự toán có dự phòng là 02:35, sớm hơn hạn 02:40 năm phút. Đúng bất đẳng thức này chưa chứng minh thời gian thực tế; nếu phân bố thời gian chạy chưa được đo hợp lệ, vẫn còn cổng xác minh hiệu năng.

### 3.2 Vì sao phải giữ cả cohort, snapshot và cutoff?

`C17` là nhãn phối hợp trong lab. HEADER, ITEM và COMPANY có snapshot ID riêng để chỉ ảnh cụ thể. Cutoff xác định phạm vi dữ liệu nguồn, không phải giờ task chạy hoặc giờ màn hình refresh.

Ba manifest cùng ghi `C17` nhưng ITEM trỏ sang `I18` là mâu thuẫn hợp đồng. Hai object cùng Completed vào 01:49 cũng có thể nhìn hai ngày dữ liệu khác nhau. Ngược lại, readyAt của HEADER sớm hơn ITEM không gây lỗi nếu cả hai ảnh bất biến đều đúng bộ snapshot đã chốt.

Những nhãn đó chỉ có giá trị khi liên kết được với nguồn được tin cậy và quyền đọc. Trong bài, tính tin cậy là giả định đầu vào; so sánh chuỗi `C17` trong JavaScript không xác thực chữ ký, người phê duyệt hay trạng thái tenant.

### 3.3 Phân biệt thời gian dữ liệu và thời gian bằng chứng

- `sourceCut`: mốc dữ liệu được yêu cầu trong ảnh nguồn.
- `readyAt`: lúc producer tổng hợp tuyên bố ảnh hoàn tất theo hợp đồng.
- `observedAt`: lúc người đánh giá đọc bằng chứng đó.
- `now`: instant đánh giá admission trong fixture.
- `admittedAt`, `finishedAt`, `publishedAt`: các mốc của lần xử lý sau admission.

Tuổi manifest trong lab là `now - observedAt`, không phải `now - sourceCut`. Ảnh tháng 11 vẫn là ảnh đúng cho báo cáo tháng 11 vào ngày 1/12. Đọc lại một manifest bất biến lúc 01:49 có thể là quan sát mới của ảnh đã ready từ 01:20. Tuy nhiên, refresh cùng một nhãn trên UI không tự chứng minh đã đọc nguồn bằng chứng mới; phải biết ý nghĩa và đường đọc của observedAt.

## 4. Phiếu thiết kế lịch, múi giờ và lần tới hạn

### 4.1 Một ứng viên lịch đơn giản để xem xét

Phiếu đề xuất dưới đây chỉ là cấu hình trên giấy:

| Trường | Đề xuất để thẩm định |
|---|---|
| Object | Chain đúng technical ID, không dùng tên hiển thị làm định danh |
| Settings Type | Simple, Daily |
| Giờ ứng viên | 01:50 |
| Time Zone | Vùng kinh doanh được tenant hỗ trợ, đối chiếu với Asia/Ho_Chi_Minh |
| Date Range | Khoảng ngày chạy đã được owner chốt |
| Owner | Chủ lịch được chỉ định qua quy trình, quyền/consent cần kiểm |
| Điều kiện ngoài lịch | Readiness, writer, thời hạn và run key của SCHED08_V1 |
| Nếu điều kiện không đạt | Không tự coi task đã được phép chạy hoặc tự dời lịch |

01:50 được chọn vì trong fixture đây là checkpoint đầu mà cả ba ảnh đã ready. Đây không phải kết luận rằng nguồn thật luôn sẵn sàng lúc 01:50. Với dữ liệu vận hành thật, giờ này cần được lựa chọn từ các bằng chứng sẵn sàng và độ trễ phù hợp, không từ một ngày thuận lợi.

Nếu chưa có cơ chế chặn trước hành động ghi được chứng minh, đề xuất này ở trạng thái **DESIGN-ONLY/HOLD triển khai**. Không cấu hình lịch ghi trực tiếp rồi hy vọng một điều kiện mô tả trong tài liệu sẽ tự được thi hành.

### 4.2 Minh họa Cron Expression, không nhập vào SAP

Một cách biểu diễn thời điểm **01:50 mỗi ngày ở vùng đã chọn** là:

```text
50 1 * * *
Minute=50; Hour=1; Day(Month)=*; Month=*; Day(Week)=*
Time Zone là một phần của định nghĩa, không nằm trong chuỗi năm field.
```

Tài liệu Cron của Datasphere dùng năm field unix-cron và mô tả tập cú pháp được hỗ trợ theo từng field. Không chép sáu hoặc bảy field từ một hệ thống khác, không mặc định mọi toán tử ở phút đều được editor chấp nhận. Tài liệu còn cung cấp preview các lần tiếp theo; preview đó phải được kiểm trước khi phê duyệt. [SAP: Schedule a Data Integration Task (with Cron Expression)](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/schedule-a-data-integration-task-with-cron-expression-169ba34.md)

Không dùng Cron để biểu diễn “khi producer báo ready”. Đó là điều kiện dữ liệu, không phải một cách viết khác của giờ.

### 4.3 Đối chiếu instant qua ngày UTC

| Giờ Việt Nam ngày 01/12/2026 | Instant UTC | Vai trò trong lab |
|---|---|---|
| 01:30+07:00 | 30/11 18:30Z | Mở cửa sổ admission |
| 01:40+07:00 | 30/11 18:40Z | Checkpoint còn ITEM chưa đủ |
| 01:50+07:00 | 30/11 18:50Z | Checkpoint đầu đủ điều kiện nguồn |
| 02:00+07:00 | 30/11 19:00Z | Có thể gặp writer C17 vẫn hoạt động |
| 02:10+07:00 | 30/11 19:10Z | Admission cuối theo hợp đồng |
| 02:40+07:00 | 30/11 19:40Z | Hạn consumer |

Điền `01:50 UTC` thay vì `01:50+07:00` làm instant muộn bảy giờ, không phải lỗi nhỏ ở cách trình bày. Lấy phần ngày UTC của 18:50Z làm business date cũng sai vì lần xử lý phục vụ kỳ/thời điểm kinh doanh đã được manifest chốt, không suy kỳ từ ngày chạy.

Với vùng có daylight saving time, giữ Region/Location và xem các lần tới hạn ở cả hai phía thay đổi. Không viết một offset cố định cho cả năm rồi gọi đó là lịch theo giờ địa phương. Khi có giờ lặp hoặc không tồn tại, cần xác minh hành vi scheduler thật và chính sách của tổ chức; bài không tự nhận một quy tắc bù giờ phổ quát.

### 4.4 Phê duyệt một lịch phải xem gì?

Hồ sơ duyệt cần đi từ định nghĩa đang xét tới phiên bản có hiệu lực. Một ảnh draft không đủ chứng minh lịch đang chạy. Các điểm cần đối chiếu trên môi trường được phép gồm object/space, owner, quyền, consent, zone, khoảng ngày và next runs. Trường chưa quan sát được ghi UNKNOWN.

Tài liệu scheduling lưu ý rằng việc lập lịch một remote table đang dùng real-time replication có thể làm thay đổi chế độ sang batch; với một số replication-flow load type cần điều kiện Delta Load Run tương ứng. Vì vậy không thêm một object vào lịch chỉ để thử mà bỏ qua tác động dữ liệu. [SAP: Scheduling Data Integration Tasks](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/scheduling-data-integration-tasks-7fa0762.md)

Bài không yêu cầu đổi chế độ hay bật lịch nào. Nếu phương án dùng replication flow hoặc remote table, người thiết kế phải bổ sung kiểm tra khả năng hỗ trợ và tác động trước, không suy điều kiện của task chain sang mọi thành phần.

## 5. Nguồn sẵn sàng: biểu diễn đủ để kiểm lại

### 5.1 Ba object bắt buộc và diễn biến giả định

| Object | Snapshot | Số dòng chuẩn | readyAt giờ Việt Nam | Ý nghĩa chuẩn |
|---|---|---:|---|---|
| HEADER | H17 | 8 | 01:20 | Đủ tám đầu chứng từ của scope |
| ITEM | I17 | 10 | 01:46 | Đủ mười dòng, gồm âm và bằng 0 |
| COMPANY | M17 | 2 | 01:32 | Đúng hai công ty trong ảnh danh mục |

Producer phải chốt ảnh có thể đọc lại. Số dòng chuẩn là kiểm soát của fixture, không phải tiêu chí duy nhất cho mọi nguồn SAP. Chứng từ có thể bị thay khóa hoặc payload mà count vẫn bằng 10; mục 7 sẽ chứng minh giới hạn đó.

| Checkpoint độc lập | HEADER | ITEM | COMPANY | Kết luận về nguồn |
|---|---|---|---|---|
| 01:30 | COMPLETE | PARTIAL, 6 dòng | RUNNING, 0 dòng | WAIT_SOURCE |
| 01:40 | COMPLETE | PARTIAL, 6 dòng | COMPLETE | WAIT_SOURCE |
| 01:50 | COMPLETE | COMPLETE, 10 dòng | COMPLETE | Đủ cổng manifest của lab |
| 02:00 | COMPLETE | COMPLETE | COMPLETE | Phải kiểm writer/run key riêng |
| 02:10 | COMPLETE | COMPLETE | COMPLETE | Phải kiểm writer, run key và thời hạn riêng |

Mỗi hàng là một lần đánh giá có dữ kiện quan sát riêng; không cộng số dòng giữa các checkpoint. PARTIAL 6 dòng không cộng thêm COMPLETE 10 dòng thành 16. Cũng không lấy thông điệp ITEM đã complete lúc 01:46 để gán cho quyết định lúc 01:40.

### 5.2 Schema manifest học tập

Mỗi object có `object`, `cohort`, `snapshot`, `sourceCut`, `state`, `expectedRows`, `observedRows`, `readyAt`, `observedAt`, `sealed`. Hợp đồng nguồn còn có rule và định nghĩa được chốt ở context. Những field này là schema lab, không phải cột hệ thống mặc định của SAP Datasphere.

Kiểm tra theo thứ tự:

1. Có đúng ba object bắt buộc, không thiếu và không lặp object.
2. Cohort/snapshot/cut đúng từng object, không chỉ cùng nhãn business date.
3. Timestamp có offset rõ; không ở tương lai so với instant quyết định.
4. Quan sát còn trong ngưỡng năm phút của lab.
5. Object COMPLETE và sealed theo hợp đồng, readyAt không sau observedAt.
6. Số dòng quan sát khớp chuẩn; nếu không, HOLD thay vì sửa chuẩn.
7. Sau admission vẫn phải đối chiếu dữ liệu nguồn đọc được và tập đích với expected độc lập.

Schema lỗi, bằng chứng mất hoặc không truy cập được không được đổi thành “nguồn chưa có phát sinh”. WAIT chỉ dùng khi có bằng chứng hợp lệ cho thấy chưa complete. Nếu không biết, dùng UNKNOWN và owner bổ sung bằng chứng.

### 5.3 ReadyAt cũ không giống observedAt cũ

Tại 01:50, HEADER ready từ 01:20 nhưng được đọc lại từ nguồn bằng chứng lúc 01:49. Tuổi quan sát là một phút, không phải ba mươi phút. Nếu người kiểm chỉ giữ bản sao manifest đọc lúc 01:30, tuổi quan sát là hai mươi phút và vượt hợp đồng.

Làm mới timestamp trong một bản sao cũ không tạo thành quan sát mới. Cần biết đường đọc và phạm vi bằng chứng, đặc biệt khi giữa hai lần có thay đổi rule, policy, quyền đọc hoặc nguồn không còn giữ được snapshot.

### 5.4 Không chỉ đợi đủ một bảng lớn

ITEM thường có nhiều dòng hơn HEADER nên dễ được xem là yếu tố duy nhất. Nhưng nếu COMPANY thuộc ảnh khác, cùng số tiền có thể bị gán sai tổ chức. Nếu HEADER và ITEM không cùng cutoff, dòng đã có mà trạng thái chứng từ chưa đúng có thể làm report thiếu hoặc thừa scope.

Điều kiện bắt buộc là **ALL** object đã cam kết, không phải “bất kỳ object nào complete” hoặc “tổng count lớn hơn ngưỡng”. Khi một reference được phép dùng ảnh khác, phải ghi rõ ảnh/reference version đó trong hợp đồng; không tự nới rule vì dữ liệu tình cờ chưa đổi.

## 6. Cửa sổ admission, hạn giao và writer xung đột

### 6.1 Một cây quyết định bằng lời

Tại một checkpoint:

- Nếu chưa tới 01:30, chưa đến cửa sổ.
- Nếu sau 02:10, ghi bỏ lỡ cửa sổ; không bắt đầu một run mới của hợp đồng này.
- Nếu owner/capability/định nghĩa chưa được xác nhận, giữ HOLD thực thi.
- Nếu logical run key đã chứng nhận, không tạo xử lý mới chỉ vì nhận lại cùng trigger.
- Nếu writer cùng target scope chưa có bằng chứng giải phóng, giữ HOLD_WRITER.
- Nếu manifest sai hoặc cũ, UNKNOWN/HOLD theo lý do; không dùng ảnh cũ như nguồn mới.
- Nếu nguồn còn PARTIAL/RUNNING hợp lệ, WAIT_SOURCE, giữ mốc đã chứng nhận trước đó.
- Nếu dự toán cộng dự phòng vượt hạn consumer, HOLD_BUDGET.
- Chỉ khi các cổng đạt mới trả quyết định ADMIT_COHORT trong mô hình.

Các nhãn trên là nhãn đánh giá của bài. Chúng không phải danh sách status chuẩn mà SAP sẽ hiển thị.

Sơ đồ sau gom các điều kiện để đọc chính sách. Mỗi nhánh dừng giữ nguyên lý do và lịch sử; thứ tự kiểm chi tiết nằm trong oracle ở mục 8. Không có mũi tên nào tạo lịch, claim writer hay thực thi tác vụ SAP.

```mermaid
flowchart TD
    A["Ứng viên tại checkpoint lab"] --> B{"Đúng hợp đồng, offset và cửa sổ?"}
    B -->|"Không"| X["NOT_DUE, MISSED_WINDOW hoặc HOLD_CONTEXT"]
    B -->|"Có"| C{"Capability, owner và consent có bằng chứng?"}
    C -->|"Không"| Y["HOLD_PREREQUISITES"]
    C -->|"Có"| D{"Logical key đã certified?"}
    D -->|"Có"| S["SKIP_CERTIFIED: không xử lý lại"]
    D -->|"Không"| E{"Inventory writer hợp lệ và scope đã rảnh?"}
    E -->|"Không"| W["UNKNOWN_WRITER hoặc HOLD_WRITER"]
    E -->|"Có"| F{"Manifest đúng ảnh, mới, COMPLETE và sealed?"}
    F -->|"Không"| R["WAIT_SOURCE, UNKNOWN hoặc HOLD theo bằng chứng"]
    F -->|"Có"| G{"Work cộng reserve còn trong hạn?"}
    G -->|"Không"| H["HOLD_BUDGET"]
    G -->|"Có"| I["ADMIT_COHORT chỉ theo giả định lab"]
    I --> J{"Readback đủ khóa và đúng payload?"}
    J -->|"Không"| K["HOLD dữ liệu: không nâng cohort"]
    J -->|"Có"| L["PASS fixture, chưa phải công bố"]
    L --> M["Cần bằng chứng runtime, deadline, owner và audience"]
```

### 6.2 Dự toán không phải bằng chứng hoàn tất

Ở 01:50, `01:50 + 20 phút + 5 phút = 02:15`, còn 25 phút tới hạn consumer 02:40. Nếu run thực tế kéo dài tới 02:45, điều kiện lúc bắt đầu không làm lần đó đúng hạn. Cần ghi admission hợp lệ, dữ liệu có thể đúng, nhưng deadline bị vi phạm và trạng thái công bố theo hợp đồng vẫn HOLD.

Ngược lại, nguồn sẵn sàng đúng 02:10 vẫn có thể được admission vì 02:35 không vượt 02:40. Điều này không gia hạn cửa sổ tới 02:15. Hai ngưỡng có mục đích khác nhau: một ngưỡng quản lý nhận việc, một ngưỡng quản lý giao kết quả.

### 6.3 Trigger lặp và lần chạy sau

Giả sử C17 được admission lúc 01:50. Tới 02:00, một checkpoint hoặc yêu cầu chạy tay khác xuất hiện. Nếu writer của target vẫn đang giữ scope, không mở một writer thứ hai. Không suy từ runtime trung bình hoặc `plannedEnd` rằng run cũ đã xong.

Một run đang Cancelling hoặc thiếu trạng thái cuối cũng không được xem là đã giải phóng target. Tài liệu Task Chain Monitor mô tả việc hủy có thể phụ thuộc vào từng child task; việc dừng một chuỗi không được hiểu là tất cả hoạt động đã ngừng lập tức. [SAP: Monitoring Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-task-chains-4142201.md)

Bài chỉ kiểm một danh sách writer quan sát được. Nó **không triển khai khóa nguyên tử**: hai tiến trình có thể cùng đọc danh sách trống rồi cùng kết luận được admission. Muốn bảo đảm chỉ có một writer thật, thiết kế vận hành phải có cơ chế claim/serialization được hỗ trợ, định danh scope và phục hồi khi mất kết nối. Không dùng hàm thuần của bài làm bằng chứng đã giải quyết race condition.

### 6.4 Đã chứng nhận khác với đang chạy

Logical run key xác định một công việc cho đúng cohort/definition/scope. Nếu C17 đã có hồ sơ chứng nhận đầy đủ và trigger giống hệt tới lại, lab trả SKIP_CERTIFIED. Điều này không nghĩa mọi yêu cầu chạy lại đều bị bỏ qua.

Khi rule đổi sang D4, nguồn có sửa muộn hoặc chủ nghiệp vụ yêu cầu tái lập, cần hợp đồng mới hoặc yêu cầu reprocess rõ ràng, cùng expected và lịch sử riêng. Không tự đổi version để né dedup, cũng không bỏ qua sửa lỗi hợp lệ chỉ vì business date giống nhau.

### 6.5 Pause schedule không phải hoàn tác dữ liệu

Tài liệu Pause/Resume mô tả dừng các lần chạy theo lịch tiếp theo nhưng vẫn giữ định nghĩa để có thể resume; với object trong replication flow còn có phạm vi pause riêng. [SAP: Pause or Resume a Scheduled Task](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/pause-or-resume-a-scheduled-task-5eb55cb.md)

Không suy ra pause là hủy run đang chạy, rollback toàn target hoặc nạp lại những checkpoint đã lỡ. Việc chạy bù cần chỉ rõ cohort nào, đầu vào nào, có bao nhiêu writer và tác động target trước khi được phép thực hiện. Bài này không gọi pause, resume hoặc cancel thật.

## 7. Fixture chứng từ và kết quả độc lập

### 7.1 Mười dòng của I17

Mọi dòng thuộc `system=S4_TRAIN`, `client=100`, `ledger=0L`, `year=2026`, ngày hạch toán `2026-11-30`. Mã document/item là chuỗi giữ số 0 đầu. `minor` là số nguyên đơn vị nhỏ nhất theo quy ước bài: VND 1, USD 1/100. Không cộng hai currency.

| Nhãn | Công ty | Document | Item | Currency | Signed minor | Ý nghĩa dùng để kiểm |
|---|---|---|---|---|---:|---|
| R01 | C100 | 000001 | 001 | VND | 1200000 | Dòng dương |
| R02 | C100 | 000001 | 002 | VND | -200000 | Item riêng, không gộp theo document |
| R03 | C100 | 000002 | 001 | VND | 0 | Phải giữ khóa dù không đổi tổng |
| R04 | C100 | 000003 | 001 | USD | 12345 | 123,45 USD |
| R05 | C100 | 000003 | 002 | USD | -345 | Khoản âm làm giảm tổng |
| R06 | C200 | 000004 | 001 | VND | 500000 | Công ty thứ hai |
| R07 | C200 | 000005 | 001 | VND | -100000 | Không được lọc bỏ dấu âm |
| R08 | C200 | 000006 | 001 | USD | 500 | 5,00 USD |
| R09 | C100 | 000007 | 001 | VND | 250000 | Nửa dương của cặp bù |
| R10 | C100 | 000008 | 001 | VND | -250000 | Nửa âm của cặp bù, vẫn là khóa riêng |

Tám đầu chứng từ là 000001 đến 000008 trong namespace của công ty tương ứng. Không suy tám đầu bằng mười dòng hoặc tám nhóm tiền; đó là các grain khác nhau.

### 7.2 Bảng chuẩn phải tính trước khi xem output

| Phạm vi | Số dòng | Tổng signed minor |
|---|---:|---:|
| C100/VND | 5 | 1000000 |
| C100/USD | 2 | 12000 |
| C200/VND | 2 | 400000 |
| C200/USD | 1 | 500 |
| Toàn bộ/VND | 7 | 1400000 |
| Toàn bộ/USD | 3 | 12500 |

Số dương VND là 1950000, số âm VND là -550000, ròng 1400000. Số dương USD là 12845, số âm USD là -345, ròng 12500. Không gọi 1412500 là một tổng nghiệp vụ hợp lệ.

Tập ITEM PARTIAL của hai checkpoint đầu chỉ có R01–R06: sáu dòng, VND1500000 và USD12000. Một bản sao thiếu R07 có thể có tổng VND **cao hơn** nguồn đủ vì khoản âm chưa được nhận. Chậm nạp không nhất thiết chỉ làm tổng thấp.

### 7.3 Ma trận chứng minh lịch và dữ liệu độc lập

| Ca | Thay đổi riêng so với ca chuẩn | Admission | Kiểm dữ liệu/ý nghĩa |
|---|---|---|---|
| A | 01:30, I PARTIAL và M RUNNING | WAIT_SOURCE | Không có quyền suy “không phát sinh” |
| B | 01:40, I còn PARTIAL | WAIT_SOURCE | Chưa nhận ảnh đầy đủ |
| C | 01:50, ba manifest đúng, không writer | ADMIT_COHORT | Cần đọc lại kết quả sau đó |
| D | 02:00, writer C17 chưa release | HOLD_WRITER | Không chạy tay chồng để thử |
| E | C17 đã chứng nhận, trigger giống hệt | SKIP_CERTIFIED | Không append lại dữ liệu |
| F | Cờ COMPLETE nhưng ITEM observedRows=9 | HOLD_SOURCE_COUNT | Không sửa expectedRows thành 9 |
| G | ITEM I18 trong bộ C17 | HOLD_CONTEXT | Count/tổng đúng không chữa context sai |
| H | Manifest quan sát cũ hơn 5 phút | UNKNOWN_EVIDENCE | Không đổi observedAt bằng giờ máy |
| I | 02:20 dù ba nguồn đã ready | MISSED_WINDOW | Cần quyết định phục hồi mới |
| J | Manifest đúng, target thiếu R03 | Admission vẫn có thể đạt | FAIL readback, tiền không đổi |
| K | Target thiếu cả R09/R10 | Admission vẫn có thể đạt | FAIL hai khóa dù tiền không đổi |
| L | R01 tăng 100000, R02 giảm 100000 | Admission vẫn có thể đạt | FAIL hai payload, count/tổng vẫn đúng |

Các ca độc lập. Không ghép G với H rồi quy toàn bộ lỗi thành stale, hoặc lấy lần C thành công để xóa lịch sử A/B đã phải chờ.

## 8. Oracle trong bộ nhớ

Đoạn mã sau tự chứa. Có thể chạy bằng JavaScript hỗ trợ `structuredClone`; không có import, network, filesystem, timer hoặc thao tác SAP. `Date` chỉ dùng phân tích instant đã ghi rõ offset; không lấy giờ thật. Hãy dự đoán A–L trước khi chạy.

`admit` là phép đánh giá hồ sơ, không giữ khóa và không khởi chạy task. `compare` nhận expected nhập độc lập, giữ nguyên mọi dòng actual để không che dòng ngoài phạm vi. Chỉ kết luận PASS cho fixture và các giả định đã nêu.

```javascript
const clone = x => structuredClone(x);
const assert = (ok, label) => { if (!ok) throw new Error(label); };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const minute = 60 * 1000;
function instant(s) {
  if (typeof s !== 'string' || !/(Z|[+-]\d{2}:\d{2})$/.test(s))
    throw new Error('OFFSET_REQUIRED');
  const t = Date.parse(s);
  if (!Number.isFinite(t)) throw new Error('INVALID_INSTANT');
  return t;
}
const contract = {
  rule: 'SCHED08_V1', cohort: 'C17', definition: 'TC08_D3',
  scope: ['C100/2026-11', 'C200/2026-11'],
  logicalKey: 'C17|TC08_D3|SALES_NOV',
  sourceCut: '2026-11-30T16:59:59Z',
  from: '2026-11-30T18:30:00Z', until: '2026-11-30T19:10:00Z',
  publicationBy: '2026-11-30T19:40:00Z',
  maxObservationAgeMinutes: 5, workMinutes: 20, reserveMinutes: 5,
  objects: {
    HEADER: {snapshot: 'H17', rows: 8, ready: '2026-11-30T18:20:00Z'},
    ITEM: {snapshot: 'I17', rows: 10, ready: '2026-11-30T18:46:00Z'},
    COMPANY: {snapshot: 'M17', rows: 2, ready: '2026-11-30T18:32:00Z'}
  }
};
const ctx = {
  now: '2026-11-30T18:50:00Z', rule: 'SCHED08_V1',
  cohort: 'C17', definition: 'TC08_D3',
  capabilityVerified: true, ownerAndConsentVerified: true,
  writerInventoryVerified: true, publicationBy: contract.publicationBy
};
function evidenceAt(now) {
  const t = instant(now);
  return Object.entries(contract.objects).map(([object, spec]) => {
    const complete = t >= instant(spec.ready);
    return {
      object, cohort: 'C17', snapshot: spec.snapshot,
      sourceCut: contract.sourceCut,
      state: complete ? 'COMPLETE' : (object === 'ITEM' ? 'PARTIAL' : 'RUNNING'),
      sealed: complete, expectedRows: spec.rows,
      observedRows: complete ? spec.rows : (object === 'ITEM' ? 6 : 0),
      readyAt: complete ? spec.ready : null,
      observedAt: new Date(t - minute).toISOString()
    };
  });
}
function answer(code, reasons = []) { return {code, reasons}; }
function admit(c, records, writers = [], certified = []) {
  let now, from, until, deadline;
  try {
    now = instant(c.now); from = instant(contract.from);
    until = instant(contract.until); deadline = instant(c.publicationBy);
  } catch (_) { return answer('UNKNOWN_CONTEXT', ['TIME']); }
  if (c.rule !== contract.rule || c.cohort !== contract.cohort ||
      c.definition !== contract.definition)
    return answer('HOLD_CONTEXT', ['RUN_CONTRACT']);
  if (deadline > instant(contract.publicationBy))
    return answer('HOLD_CONTEXT', ['DEADLINE_EXTENDED']);
  if (now < from) return answer('NOT_DUE');
  if (now > until) return answer('MISSED_WINDOW');
  if (!c.capabilityVerified || !c.ownerAndConsentVerified)
    return answer('HOLD_PREREQUISITES');
  if (!Array.isArray(certified) || certified.some(x => typeof x !== 'string'))
    return answer('UNKNOWN_CONTEXT', ['CERTIFIED_SET']);
  if (certified.includes(contract.logicalKey)) return answer('SKIP_CERTIFIED');
  if (c.writerInventoryVerified !== true || !Array.isArray(writers) ||
      writers.some(w => !w || !Array.isArray(w.scope) || w.scope.length === 0 ||
        w.scope.some(s => typeof s !== 'string' || s === '') ||
        typeof w.released !== 'boolean'))
    return answer('UNKNOWN_WRITER');
  if (writers.some(w => w.released !== true &&
      Array.isArray(w.scope) && w.scope.some(s => contract.scope.includes(s))))
    return answer('HOLD_WRITER');
  const wanted = Object.keys(contract.objects).sort();
  if (!Array.isArray(records) || records.some(r => !r || typeof r !== 'object') ||
      !same(records.map(x => x.object).sort(), wanted))
    return answer('UNKNOWN_EVIDENCE', ['OBJECT_SET']);
  for (const r of records) {
    const spec = contract.objects[r.object];
    if (r.cohort !== contract.cohort || r.snapshot !== spec.snapshot ||
        r.sourceCut !== contract.sourceCut || r.expectedRows !== spec.rows)
      return answer('HOLD_CONTEXT', [r.object]);
    let observed;
    try { observed = instant(r.observedAt); }
    catch (_) { return answer('UNKNOWN_EVIDENCE', ['OBSERVED_AT', r.object]); }
    if (observed > now || now - observed >
        contract.maxObservationAgeMinutes * minute)
      return answer('UNKNOWN_EVIDENCE', ['OBSERVATION_AGE', r.object]);
    if (!Number.isSafeInteger(r.observedRows) || r.observedRows < 0)
      return answer('UNKNOWN_EVIDENCE', ['ROW_METRIC', r.object]);
    if (!['COMPLETE','PARTIAL','RUNNING'].includes(r.state))
      return answer('UNKNOWN_EVIDENCE', ['STATE', r.object]);
    if (r.state !== 'COMPLETE') return answer('WAIT_SOURCE', [r.object]);
    if (r.sealed !== true) return answer('HOLD_UNSEALED', [r.object]);
    let ready;
    try { ready = instant(r.readyAt); }
    catch (_) { return answer('UNKNOWN_EVIDENCE', ['READY_AT', r.object]); }
    if (ready > observed || ready < instant(contract.sourceCut))
      return answer('UNKNOWN_EVIDENCE', ['READY_ORDER', r.object]);
    if (r.observedRows !== spec.rows)
      return answer('HOLD_SOURCE_COUNT', [r.object]);
  }
  if (now + (contract.workMinutes + contract.reserveMinutes) * minute > deadline)
    return answer('HOLD_BUDGET');
  return answer('ADMIT_COHORT', [contract.logicalKey]);
}
const raw = [
  ['R01','C100','000001','001','VND',1200000],
  ['R02','C100','000001','002','VND',-200000],
  ['R03','C100','000002','001','VND',0],
  ['R04','C100','000003','001','USD',12345],
  ['R05','C100','000003','002','USD',-345],
  ['R06','C200','000004','001','VND',500000],
  ['R07','C200','000005','001','VND',-100000],
  ['R08','C200','000006','001','USD',500],
  ['R09','C100','000007','001','VND',250000],
  ['R10','C100','000008','001','VND',-250000]
];
const sourceRows = raw.map(([id, company, document, item, currency, minor]) => ({
  id, system: 'S4_TRAIN', client: '100', ledger: '0L', company,
  year: '2026', document, item, postingDate: '2026-11-30', currency, minor
}));
// Expected được nhập như một chuẩn độc lập, không lấy từ output transform.
const expectedRaw = [
  ['C100','000001','001','VND',1200000],
  ['C100','000001','002','VND',-200000],
  ['C100','000002','001','VND',0],
  ['C100','000003','001','USD',12345],
  ['C100','000003','002','USD',-345],
  ['C200','000004','001','VND',500000],
  ['C200','000005','001','VND',-100000],
  ['C200','000006','001','USD',500],
  ['C100','000007','001','VND',250000],
  ['C100','000008','001','VND',-250000]
];
const expected = expectedRaw.map(([company, document, item, currency, minor]) => ({
  system: 'S4_TRAIN', client: '100', ledger: '0L', company,
  year: '2026', document, item, postingDate: '2026-11-30', currency, minor
}));
const fields = ['system','client','ledger','company','year','document','item'];
const key = r => JSON.stringify(fields.map(f => r[f]));
const payload = r => JSON.stringify([r.postingDate, r.currency, r.minor]);
function invalid(r) {
  return fields.some(f => typeof r[f] !== 'string' ||
    r[f] === '' || r[f].trim() !== r[f]) ||
    r.postingDate !== '2026-11-30' ||
    !['VND','USD'].includes(r.currency) || !Number.isSafeInteger(r.minor);
}
function groups(rows) {
  const m = new Map();
  for (const r of rows) {
    const k = key(r); if (!m.has(k)) m.set(k, []); m.get(k).push(r);
  }
  return m;
}
function totals(rows) {
  const t = {VND: 0, USD: 0};
  for (const r of rows) {
    if (invalid(r)) throw new Error('INVALID_ROW_BEFORE_TOTAL');
    t[r.currency] += r.minor;
    if (!Number.isSafeInteger(t[r.currency])) throw new Error('UNSAFE_SUM');
  }
  return t;
}
function compare(exp, actual) {
  assert(exp.every(r => !invalid(r)), 'EXPECTED_VALID');
  const e = groups(exp), a = groups(actual);
  assert(e.size === exp.length, 'EXPECTED_UNIQUE');
  const bad = actual.filter(invalid).length;
  const missing = [...e.keys()].filter(k => !a.has(k)).length;
  const extra = [...a.keys()].filter(k => !e.has(k)).length;
  const copies = actual.length - a.size;
  let changed = 0;
  for (const [k, er] of e) {
    const ar = a.get(k);
    if (ar && ar.length === 1 && payload(er[0]) !== payload(ar[0])) changed++;
  }
  const pass = bad === 0 && missing === 0 && extra === 0 && copies === 0 &&
    changed === 0 && actual.length === exp.length;
  return {pass, rows: actual.length, keys: a.size, bad, missing, extra,
    copies, changed, totals: bad ? null : totals(actual)};
}
const good = evidenceAt(ctx.now);
assert(instant('2026-12-01T01:50:00+07:00') === instant(ctx.now), 'TIMEZONE');
assert(admit({...ctx, now:'2026-11-30T18:30:00Z'},
  evidenceAt('2026-11-30T18:30:00Z')).code === 'WAIT_SOURCE', 'A');
assert(admit({...ctx, now:'2026-11-30T18:40:00Z'},
  evidenceAt('2026-11-30T18:40:00Z')).code === 'WAIT_SOURCE', 'B');
assert(admit(ctx, good).code === 'ADMIT_COHORT', 'C');
const busy = [{scope:['C100/2026-11'], state:'CANCELLING', released:false,
  plannedEnd:'2026-11-30T18:55:00Z'}];
assert(admit({...ctx, now:'2026-11-30T19:00:00Z'},
  evidenceAt('2026-11-30T19:00:00Z'), busy).code === 'HOLD_WRITER', 'D');
assert(admit(ctx, good, [], [contract.logicalKey]).code === 'SKIP_CERTIFIED', 'E');
const wrongCount = clone(good); wrongCount.find(x => x.object === 'ITEM').observedRows = 9;
assert(admit(ctx, wrongCount).code === 'HOLD_SOURCE_COUNT', 'F');
const wrongCut = clone(good); wrongCut.find(x => x.object === 'ITEM').snapshot = 'I18';
assert(admit(ctx, wrongCut).code === 'HOLD_CONTEXT', 'G');
const stale = clone(good); stale[0].observedAt = '2026-11-30T18:44:00Z';
assert(admit(ctx, stale).code === 'UNKNOWN_EVIDENCE', 'H');
assert(admit({...ctx, now:'2026-11-30T19:20:00Z'},
  evidenceAt('2026-11-30T19:20:00Z')).code === 'MISSED_WINDOW', 'I');
assert(compare(expected, sourceRows).pass, 'SOURCE_READBACK');
const j = sourceRows.filter(r => r.id !== 'R03');
const k = sourceRows.filter(r => !['R09','R10'].includes(r.id));
const l = clone(sourceRows); l[0].minor += 100000; l[1].minor -= 100000;
for (const [label, rows, miss, change] of [['J',j,1,0],['K',k,2,0],['L',l,0,2]]) {
  const result = compare(expected, rows);
  assert(!result.pass && result.missing === miss && result.changed === change, label);
  assert(same(result.totals, {VND:1400000, USD:12500}), label + '_SAME_TOTALS');
}
assert(same(totals(sourceRows), {VND:1400000, USD:12500}), 'BASELINE');
assert(same(totals(sourceRows.slice(0,6)), {VND:1500000, USD:12000}), 'PARTIAL');
const duplicateZero = [...clone(sourceRows), clone(sourceRows[2])];
assert(compare(expected, duplicateZero).copies === 1, 'DUPLICATE_ZERO');
const wrongKey = clone(sourceRows); wrongKey[2].document = '999999';
assert(compare(expected, wrongKey).missing === 1 &&
  compare(expected, wrongKey).extra === 1, 'WRONG_ZERO_KEY');
const invalidAmount = clone(sourceRows); invalidAmount[2].minor = null;
assert(compare(expected, invalidAmount).bad === 1 &&
  compare(expected, invalidAmount).totals === null, 'NULL_NOT_ZERO');
const future = clone(good); future[0].observedAt = '2026-11-30T18:51:00Z';
assert(admit(ctx, future).code === 'UNKNOWN_EVIDENCE', 'FUTURE');
const noOffset = clone(good); noOffset[0].observedAt = '2026-11-30T18:49:00';
assert(admit(ctx, noOffset).code === 'UNKNOWN_EVIDENCE', 'NO_OFFSET');
const absent = good.filter(x => x.object !== 'COMPANY');
assert(admit(ctx, absent).code === 'UNKNOWN_EVIDENCE', 'MISSING_OBJECT');
const repeated = [...clone(good), clone(good[0])];
assert(admit(ctx, repeated).code === 'UNKNOWN_EVIDENCE', 'DUPLICATE_OBJECT');
const unsealed = clone(good); unsealed[1].sealed = false;
assert(admit(ctx, unsealed).code === 'HOLD_UNSEALED', 'UNSEALED');
assert(admit({...ctx, capabilityVerified:false}, good).code ===
  'HOLD_PREREQUISITES', 'CAPABILITY');
assert(admit({...ctx, writerInventoryVerified:false}, good).code ===
  'UNKNOWN_WRITER', 'WRITER_INVENTORY');
assert(admit(ctx, good, [{released:false}]).code === 'UNKNOWN_WRITER', 'WRITER_SCHEMA');
const wrongState = clone(good); wrongState[1].state = 'NOT_A_STATE';
assert(admit(ctx, wrongState).code === 'UNKNOWN_EVIDENCE', 'UNKNOWN_STATE');
assert(admit(ctx, [null]).code === 'UNKNOWN_EVIDENCE', 'NULL_RECORD');
assert(admit({...ctx, publicationBy:'2026-11-30T19:50:00Z'}, good).code ===
  'HOLD_CONTEXT', 'NO_DEADLINE_EXTENSION');
assert(admit({...ctx, publicationBy:'2026-11-30T19:10:00Z'}, good).code ===
  'HOLD_BUDGET', 'BUDGET');
assert(admit({...ctx, now:contract.until}, evidenceAt(contract.until)).code ===
  'ADMIT_COHORT', 'LAST_INCLUSIVE');
assert(admit({...ctx, now:'2026-11-30T19:10:00.001Z'},
  evidenceAt('2026-11-30T19:10:00.001Z')).code === 'MISSED_WINDOW', 'AFTER_END');
const boundary = clone(good); boundary[0].observedAt = '2026-11-30T18:45:00Z';
assert(admit(ctx, boundary).code === 'ADMIT_COHORT', 'AGE_FIVE_ALLOWED');
assert(compare(expected, [...sourceRows].reverse()).pass, 'ORDER_INDEPENDENT');
assert(admit(ctx, [...good].reverse()).code === 'ADMIT_COHORT', 'MANIFEST_ORDER');
const readback = compare(expected, clone(sourceRows));
assert(readback.pass, 'TARGET_READBACK');
console.log('A/B WAIT_SOURCE; C ADMIT; D HOLD_WRITER; E SKIP_CERTIFIED');
console.log('F HOLD_SOURCE_COUNT; G HOLD_CONTEXT; H UNKNOWN; I MISSED_WINDOW');
console.log('J missing1; K missing2; L changed2; totals unchanged');
console.log('SOURCE/TARGET 10 keys; VND1400000/USD12500 minor');
console.log('ALL_SYNTHETIC_READINESS_ASSERTIONS_PASSED');
```

### 8.1 Đọc kết quả đúng giới hạn

A và B không bắt đầu vì dữ liệu chưa đạt; C chỉ là quyết định admission. D không được mở writer mới, kể cả plannedEnd đã qua. E không tạo một lần xử lý mới. F/G/H/I lần lượt chỉ ra count nguồn, context, bằng chứng và cửa sổ thời gian, không được gộp thành “lịch lỗi”.

J thiếu một khóa bằng 0; K thiếu hai khóa bù nhau; L sai hai payload. Cả ba vẫn có VND1400000/USD12500. Đây là lý do cổng thời gian và cổng manifest không đủ thay đối chiếu dữ liệu.

Một state không thuộc schema, inventory writer chưa được xác minh hoặc đề xuất tự nới deadline cũng bị chặn trong oracle. Một mốc consumer sớm hơn có thể dùng để kiểm ngân sách chặt hơn; không được đặt mốc muộn hơn hợp đồng rồi gọi là cùng SLA.

Các hàm so sánh không tự sửa actual. Đặc biệt, không lọc một công ty lạ khỏi target trước khi kiểm rồi báo scope khớp. Nếu người dùng chỉ được đọc một scope, expected và actual phải cùng phạm vi được phép; phần ngoài quyền cần người có thẩm quyền kiểm theo đường riêng, không mở rộng quyền chỉ để hoàn thành bài.

### 8.2 Những gì oracle chưa làm

Oracle chưa kiểm schema/source API SAP, giao dịch snapshot xuyên object, xác thực manifest, giữ writer nguyên tử, queue/retry thật, độ bền dữ liệu hay hành vi consumer. `capabilityVerified=true` và `ownerAndConsentVerified=true` chỉ là dữ kiện giả định cho ca thử, không chứng minh các điều kiện đó trên tenant.

Hàm dừng ở lý do đầu tiên theo thứ tự kiểm. Một ca có nhiều lỗi cần một hồ sơ chẩn đoán đầy đủ ngoài kết luận ngắn; không diễn giải lý do đầu tiên thành nguyên nhân gốc duy nhất. Việc đảo thứ tự manifest vẫn cho cùng quyết định ở ca chuẩn, nhưng nhiều lỗi đồng thời có thể đổi lý do được báo trước.

Danh sách writer đầy đủ và giá trị `released` cũng chỉ là đầu vào đã được giả định có bằng chứng trong fixture. Không đủ bằng chứng về writer thì giữ HOLD, không đặt `released=true` để cho ca chạy qua. Các phép tính tại đúng biên chỉ chứng minh rule lab đã cài như mô tả; không chứng minh đồng hồ hoặc lịch SAP có độ chính xác mili giây.

## 9. Sản phẩm mẫu: từ admission tới hồ sơ công bố

**Bối cảnh và đầu vào:** Chuẩn bị dữ liệu tháng 11 cho báo cáo tài chính từ S4_TRAIN/client100/ledger0L, scope SALES_NOV của C100/C200. Hồ sơ dùng duy nhất hợp đồng SCHED08_V1, chain TC08_D3 và bộ C17=(H17,I17,M17) của mục 3; mười dòng chứng từ và expected nhập độc lập ở mục 7–8 là chuẩn đối chiếu. Lịch 01:50 vùng Việt Nam ở mục 4 là ứng viên thiết kế, không được đồng nhất với cơ chế năm checkpoint của lab.

**Sản phẩm đầu ra hoàn chỉnh:** Bộ hồ sơ gồm phiếu lịch đề xuất, bộ điều kiện nghiệm thu dưới đây, timeline có cổng bằng chứng, phiếu WAIT 01:30 và phiếu REVIEW 01:50. Kết quả cuối của ví dụ là dữ liệu fixture đạt nhưng công bố runtime vẫn HOLD, không phải một lịch SAP đã được tạo. Các điểm thiết kế và cách phục hồi nằm ngay trong mục 9.3–9.5.

| Mã | Given: điều kiện đầu vào | When: lúc đánh giá | Then: kết quả và bằng chứng giữ lại |
|---|---|---|---|
| AC1 | C17 đúng; HEADER đủ, ITEM mới 6/10, COMPANY chưa xong | Checkpoint 01:30 hợp lệ | WAIT_SOURCE; giữ cohort đã chứng nhận trước, lưu riêng thiếu hụt, không nạp/công bố C17 |
| AC2 | Đủ H17/I17/M17, sealed, quan sát mới 1 phút; quyền/capability giả định đủ; chưa certified và không writer | Checkpoint 01:50; budget 20+5 phút | ADMIT_COHORT trong lab; dự toán có dự phòng 02:15 trước hạn 02:40, chưa ghi actual finish |
| AC3 | Writer cùng scope đang Cancelling, released=false, plannedEnd=01:55 | Đánh giá độc lập lúc 02:00 | HOLD_WRITER; plannedEnd đã qua không phải bằng chứng release |
| AC4 | Admission đạt nhưng readback thiếu R03 hoặc thiếu cặp R09/R10 | So khóa và payload sau xử lý giả lập | HOLD dữ liệu dù tổng currency không đổi; ghi đúng khóa thiếu, không giảm expected để hợp thức hóa |
| AC5 | Nguồn mới đủ sau 02:10; các cổng khác đạt | Đánh giá độc lập lúc 02:20 | MISSED_WINDOW; không mở thêm run trong hợp đồng, lập yêu cầu phục hồi có owner thay vì tự nới giờ |
| AC6 | Fixture đủ 10 khóa, không thiếu/thừa/lặp/sai; chưa có actual finish, publishedAt và owner evidence | Kết thúc phiếu REVIEW 01:50 | PASS chỉ cho fixture; runtime/publication HOLD tới khi có bằng chứng được phép, không chế run ID |

Các AC là các ca độc lập của cùng chính sách, không cộng dồn writer hay lỗi dữ liệu vào ca chuẩn. AC2 là đầu vào thuận lợi, còn AC1/AC3/AC4/AC5 kiểm các nhánh dừng có ý nghĩa; AC6 chặn việc biến một bài thử thành bằng chứng đã phát hành.

### 9.1 Timeline kỳ vọng, không phải nhật ký tenant

| Bước | Khoảng giờ Việt Nam dự kiến | Bằng chứng bắt buộc | Nếu thiếu |
|---|---|---|---|
| Tiếp nhận C17 | 01:50 | Bộ manifest đúng, writer/run key, cổng thực thi | Không admission |
| Đọc/nạp ảnh chốt | 01:50–01:58 | H17/I17/M17 liên kết đúng lần xử lý | HOLD cohort |
| Biến đổi | 01:58–02:05 | Rule/definition và output đúng grain | HOLD dữ liệu |
| Đối chiếu | 02:05–02:09 | Đủ khóa, payload, nhóm currency, ngoại lệ 0 | Không chứng nhận |
| Đề nghị công bố | 02:09–02:10 | Người xác nhận, audience, hạn 02:40 | HOLD consumer |

Tổng dự kiến là 20 phút. Một timeline ghi trong tài liệu không phải bằng chứng run đã xảy ra. Trong runtime thật phải bổ sung mốc quan sát, ID được hệ thống cấp và trạng thái child task phù hợp. Không tạo một run ID trông thật để điền chỗ trống.

SAP cung cấp lịch sử task chain và chi tiết từng child task trong monitor. Thời gian/status ở màn tổng hợp và monitor chi tiết có thể cập nhật khác nhau; khi đối chiếu cần nối đúng lần chạy, không ghép Last Run của hôm nay với log con hôm qua. [SAP: Monitoring Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-task-chains-4142201.md)

### 9.2 Hai hồ sơ giữ nguyên lịch sử

Hồ sơ checkpoint đầu chưa ready:

```text
Artifact: SYN_SCHED08_CHECK_0130 / IN_MEMORY_DESIGN_ONLY
Business scope: SALES_NOV; C17; TC08_D3; SCHED08_V1
Decision instant: 2026-12-01T01:30:00+07:00
Equivalent UTC: 2026-11-30T18:30:00Z
Source cut: 2026-11-30T16:59:59Z
HEADER: H17 COMPLETE, 8 expected / 8 observed
ITEM: I17 PARTIAL, 10 expected / 6 observed
COMPANY: M17 RUNNING, 2 expected / 0 observed
Decision: WAIT_SOURCE, do not advance certified cohort
Owner action in runbook: verify upstream completion evidence within admitted scope
SAP execution / actual schedule: NOT_EXECUTED
```

Hồ sơ ở checkpoint 01:50 và kết quả giả lập được kiểm:

```text
Artifact: SYN_SCHED08_C17_REVIEW / IN_MEMORY_ONLY
Context: C17 | TC08_D3 | SALES_NOV | SCHED08_V1
Admission evaluated at: 2026-12-01T01:50:00+07:00
Manifests: H17=8; I17=10; M17=2; sealed and observations age1min
Admission result: ADMIT_COHORT under lab assumptions
Source/target fixture readback: 10 rows / 10 keys
Missing / extra / duplicate copies / changed payload: 0 / 0 / 0 / 0
C100/VND=1000000; C100/USD=12000 minor
C200/VND=400000; C200/USD=500 minor
Totals: VND1400000; USD12500 minor; currencies not added
Planned finish: 02:10+07; reserved finish02:15+07; consumer limit02:40+07
Data decision: PASS for explicit fixture only
Actual finish / actual publishedAt / schedule owner evidence: NOT_OBSERVED
Runtime and publication decision: HOLD until authorized runtime evidence exists
```

Hồ sơ sau không ghi đè hồ sơ 01:30. Đã có một thời điểm chưa đủ nguồn là thông tin quan trọng cho đánh giá giờ lịch, không phải lỗi cần xóa khỏi lịch sử.

### 9.3 Bảng trạng thái vận hành nên đủ nghĩa

| Kết quả quan sát | Ý nghĩa | Quyết định được phép ghi |
|---|---|---|
| Chưa có log tại giờ dự kiến | Có thể chưa trigger, thiếu quyền xem hoặc log chậm | UNKNOWN, cần kiểm đúng phạm vi |
| Scheduled/Next Run có giá trị | Có cấu hình thời gian | Chưa chứng minh run hay readiness |
| Run kỹ thuật Completed | Hoạt động đã kết thúc theo status | Chưa chứng minh dữ liệu đủ/đúng |
| Manifest đủ nhưng target sai | Admission có thể hợp lệ, thực thi/readback không đạt | HOLD dữ liệu, giữ cohort trước |
| Target đúng nhưng trễ 02:40 | Tính đúng và đúng hạn khác nhau | Ghi vi phạm deadline, không sửa giờ cũ |
| Bằng chứng runtime và data đều đạt | Có thể trình phát hành đúng phạm vi | Chỉ công bố khi có owner và audience đã chốt |

Task Logs cung cấp các trường như thời gian bắt đầu, duration, object, activity, trạng thái và định danh log, với một số metric phụ thuộc loại hoạt động. Metric trống không mặc nhiên là 0; count hiện trên monitor không tự trở thành số dòng nghiệp vụ được chọn. [SAP: Reviewing Task Logs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/reviewing-task-logs-399e52f.md)

### 9.4 Khôi phục khi quá hạn

Nếu tới 02:10 ITEM vẫn PARTIAL, không cập nhật mốc hoàn tất và không trình báo cáo như đã có C17. Hồ sơ cần ghi object còn thiếu, cut cuối đủ bằng chứng, owner nguồn, mức ảnh hưởng và thời điểm đánh giá tiếp theo được phép.

Khi ITEM ready sau đó, câu hỏi là có tạo yêu cầu reprocess có kiểm soát hay giữ báo cáo cũ kèm nhãn hay không. Đây là quyết định nghiệp vụ/vận hành, không do scheduler tự suy. Một yêu cầu chạy bù phải giữ đúng snapshot hoặc giải thích đã đổi sang ảnh mới; khớp tổng cuối không cho phép xóa dấu vết các lượt đã bỏ lỡ.

Nếu chain thất bại giữa chừng, cần phân biệt một run mới với retry phần thất bại. Tài liệu mô tả retry task chain có thể tiếp tục từ phần đã lỗi thay vì chạy lại mọi task đã thành công. Vì vậy các output cũ được giữ lại vẫn phải đúng cohort và còn hợp lệ để tái sử dụng. [SAP: Monitoring Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-task-chains-4142201.md)

Đổi hết status sang Success hoặc bật bỏ qua lỗi không phải phương án làm nguồn sẵn sàng. Nếu thiết kế có nhánh lỗi được bỏ qua, phải chứng minh nhánh đó không thuộc cổng bắt buộc của sản phẩm; bài này coi cả HEADER, ITEM, COMPANY là bắt buộc.

### 9.5 Những quyết định thiết kế đáng giữ

| Quyết định | Vì sao chọn | Rủi ro bị ngăn |
|---|---|---|
| Tách trigger khỏi admission | Đúng giờ không tạo readiness | Chạy vào ảnh nguồn dở dang |
| Pin ba snapshot trong một cohort | Cần tái lập phép đọc xuyên object | Trộn H17/I18/M17 cùng status xanh |
| Giữ observedAt riêng sourceCut | Tháng dữ liệu cũ có thể đúng nhưng bằng chứng cũ không đủ | Đo freshness sai hoặc refresh giả |
| Chốt latest admission riêng consumer deadline | Cần quản lý nhận việc và giao việc độc lập | Tự gia hạn cửa sổ hoặc ký đúng hạn từ dự toán |
| Dùng logical run key và kiểm writer | Trigger lặp không phải công việc mới | Append replay, writer chồng |
| So chi tiết trước tổng currency | Dòng 0 và cặp bù tổng vẫn là chứng từ | PASS từ count/tổng bằng nhau |
| Giữ hồ sơ WAIT, HOLD và PASS riêng | Một lần tốt về sau không đổi quá khứ | Xóa dấu vết nguồn trễ và thay chuẩn tùy ý |

**Ngoại lệ quan trọng:** Nếu sourceCut hoặc ảnh nguồn không thể dựng lại, không tự tạo snapshot ID rồi coi đã khóa nguồn. Nếu không xác minh được owner/consent hay trạng thái writer, giữ UNKNOWN/HOLD đúng cổng. Nếu source có sửa muộn hợp lệ, tạo expected mới gắn phê duyệt và lịch sử, không nhét thay đổi vào C17 im lặng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Dấu hiệu/hệ quả | Cách sửa trong thiết kế |
|---|---|---|
| “Chạy sau tác vụ nguồn 10 phút là chắc đủ” | Runtime nguồn biến động; ảnh vẫn PARTIAL | Kiểm manifest/object/cohort, không dùng khoảng cách giờ làm chứng nhận |
| Chỉ đợi ITEM, bỏ COMPANY | Đúng tiền nhưng sai tổ chức hoặc label | Chốt danh sách ALL object/reference version bắt buộc |
| Cờ COMPLETE nhưng observedRows thiếu | Run xanh hoặc cờ ready che output dở | Giữ HOLD_SOURCE_COUNT và đọc lại source/target |
| Lấy MAX posting time làm cutoff đã bao phủ | Bỏ sót chứng từ cũ, dòng xóa hoặc partition chậm | Dùng bằng chứng continuity/snapshot theo cơ chế nguồn hỗ trợ |
| Ghi giờ không có offset | Chạy lệch ngày hoặc bảy giờ | Lưu instant và vùng kinh doanh, kiểm preview |
| Cứ tới giờ là tạo run mới | Writer cũ chưa xong hoặc trigger bị gửi lại | Kiểm logical run key, trạng thái release và serialization thật |
| Quá plannedEnd thì tự coi writer hết | Run chậm hoặc cancel chưa xong | Đòi bằng chứng cuối, không dùng timeout suy luận quyền ghi |
| Đặt retry vô hạn tới khi xanh | Qua cửa sổ, tăng tải, trộn ảnh nguồn | Retry hữu hạn theo hợp đồng; quá hạn cần quyết định phục hồi |
| Missing metric được đổi thành 0 | Nhận sai không còn dữ liệu/tồn | UNKNOWN, xác minh semantics và quyền quan sát |
| Count/tổng đúng thì công bố | J/K/L vẫn sai khóa hoặc payload | So hai phía, multiplicity, currency và dòng 0 |
| Pause lịch được xem là rollback | Target hoặc child task có thể còn tác động | Kiểm riêng schedule, run, target và khả năng phục hồi |
| Dùng oracle làm bằng chứng tenant | Cổng lab không tạo task/lock/SAP proof | Tách PASS fixture khỏi runtime NOT_EXECUTED |

## Bài thực hành

Các bài sau độc lập. Không tạo lịch hoặc truy cập SAP. Tính trên giấy hoặc thay hằng số trong bộ nhớ, giữ nguyên các ca gốc để so lại.

### Bài 1. Duyệt giờ ứng viên

**Đầu vào:** Lịch đề xuất 01:50 mỗi ngày theo vùng Việt Nam. Một bản review lại ghi `50 1 * * *`, Time Zone=UTC; ngày preview đầu là 01/12/2026 01:50Z.

**Đầu ra:** Instant UTC đúng cho 01:50 Việt Nam ngày 1/12, độ lệch giữa hai phương án và ba điều kiện ngoài thời gian vẫn phải kiểm. Giải thích vì sao chuỗi cron nhìn giống nhau chưa chứng minh cùng lịch.

### Bài 2. Chọn checkpoint sớm nhất

**Đầu vào:** HEADER ready01:20, COMPANY ready01:32, ITEM ready01:46. Có các checkpoint 01:30/01:40/01:50/02:00/02:10. Mỗi lần quan sát đúng snapshot, còn mới một phút, không writer, chưa certified, cổng thực thi được giả định đủ. Giữ nguyên budget20+reserve5, consumer02:40.

**Đầu ra:** Checkpoint đầu được admission; lý do hai checkpoint trước không đạt; mốc dự toán cộng dự phòng; kết luận nếu chỉ có một lịch Daily01:30 mà chưa có cơ chế kiểm lại được triển khai.

### Bài 3. Cờ ready không đủ

**Đầu vào:** Tại01:50, ba manifest đúng như ca C nhưng source/target đọc lại có hai biến thể độc lập: X thiếu R03; Y thiếu R09 và R10. Manifest vẫn báo10 dòng. Một người so tổng VND/USD và muốn phát hành.

**Đầu ra:** Số dòng/khóa thiếu, tổng mỗi currency, quyết định admission so với quyết định dữ liệu, và bằng chứng cần điều tra để giải thích mâu thuẫn manifest–readback. Không sửa expectedRows cho khớp output.

### Bài 4. Biên thời gian và bằng chứng

**Đầu vào:** Bốn ca độc lập: A có now01:50, observedAt01:45; B có observedAt01:44:59; C nguồn đầy đủ nhưng now02:10:00; D nguồn đầy đủ nhưng now02:10:00.001. Các điều kiện khác của lab đạt.

**Đầu ra:** Quyết định từng ca theo rule inclusive đã nêu, tuổi bằng chứng hoặc độ lệch cửa sổ, và lý do không suy độ chính xác runtime SAP từ các biên thử trong JavaScript.

### Bài 5. Trigger sau và writer cũ

**Đầu vào:** C17 admission01:50. Tại02:00, writer đang Cancelling, plannedEnd01:55, released=false. Tại02:10, có hai phương án độc lập: P đã có hồ sơ certified đúng logical key; Q chỉ có lời nói “chắc xong” và thiếu trạng thái cuối. Không thay definition hoặc cohort.

**Đầu ra:** Quyết định02:00, P và Q; ba loại bằng chứng cần trước khi đánh giá phục hồi. Nêu hạn chế race của việc hai tiến trình chỉ cùng gọi hàm `admit`.

### Bài 6. Viết hồ sơ khi dữ liệu đúng nhưng trễ

**Đầu vào:** Ca C có admission hợp lệ01:50. Bộ readback đúng10 khóa, VND1400000/USD12500 minor. Nhật ký giả định cho biết run thực sự kết thúc02:45, consumer deadline02:40. Chưa có bằng chứng consumer đã dùng đúng phiên bản; owner hỏi có thể ghi “PASS đúng hạn” vì dự toán ban đầu là02:10 không.

**Đầu ra:** Một phiếu ngắn tách admission, dữ liệu, deadline và consumer; số phút trễ; lịch sử phải giữ; một điều kiện xem lại cho run sau không tự thay SLA hoặc tạo lịch mới.

<details>
<summary>Gợi ý tự đối chiếu sáu bài thực hành</summary>

**Bài1.** Instant đúng là30/11/2026 18:50Z, bằng01/12 01:50+07:00. Phương án01/12 01:50Z muộn7 giờ, tức08:50 Việt Nam. Zone là thành phần hợp đồng riêng với chuỗi cron. Ngoài thời gian còn phải kiểm readiness đúng cohort/snapshot, cổng owner/quyền/consent/capability, writer/run key và ngân sách; nêu ít nhất ba nhóm, không coi preview là bằng chứng nguồn.

**Bài2.** 01:50 là checkpoint đầu sau khi cả ba ready. 01:30 thiếu ITEM và COMPANY;01:40 còn thiếu ITEM. Dự toán có dự phòng là02:15, trước02:40 hai mươi lăm phút. Nếu chỉ có Daily01:30, không có căn cứ nói tự thử lại01:40/01:50. Đặc tả kiểm lại chưa triển khai phải được ghi HOLD tích hợp; không biến bảng checkpoint thành lịch thật.

**Bài3.** X có9 dòng/9 khóa, thiếu R03, tổng vẫn VND1400000/USD12500. Y có8 dòng/8 khóa, thiếu R09/R10, hai tổng cũng không đổi. Admission theo bộ manifest có thể đạt trong mô hình nhưng dữ liệu đọc lại FAIL; không công bố. Cần đối chiếu cut, scope, nguồn manifest/count, mốc đọc source/target và bản triển khai/run; nguyên nhân có thể là manifest không phản ánh ảnh đọc hoặc lỗi xử lý, chưa được tự kết luận một nguyên nhân duy nhất.

**Bài4.** A có tuổi5 phút, đạt biên age và ADMIT nếu các cổng khác đạt. B tuổi5 phút1 giây, UNKNOWN_EVIDENCE. C ở đúng02:10, admission vẫn được phép, mốc dự toán có dự phòng02:35. D vượt cửa sổ1 mili giây, MISSED_WINDOW. Đây là thử rule và parse instant của fixture; chưa đo đồng hồ, queue, trigger hoặc độ phân giải log thật.

**Bài5.** 02:00 HOLD_WRITER; plannedEnd không release quyền ghi. P trả SKIP_CERTIFIED, không append lại C17. Q giữ UNKNOWN/HOLD khi chưa có bằng chứng cuối và writer release; không tự ghi certified. Cần nối logical key/definition/cohort và source snapshot; trạng thái cuối/target scope/writer release; readback đủ khóa/payload cùng hồ sơ chứng nhận. Hai hàm thuần cùng đọc trạng thái trống có thể cùng ADMIT; cần serialization/claim thật được kiểm chứng, không tuyên bố oracle có distributed lock.

**Bài6.** Có thể ghi “Admission PASS theo hồ sơ lúc01:50; data PASS cho10 khóa theo expected C17; deadline FAIL trễ5 phút; consumer UNKNOWN/HOLD. Dự toán không phải actual. Giữ phiếu WAIT01:30, admission01:50 và readback/finish02:45; không đổi timestamp để khớp hạn. Run sau cần đánh giá phân bố readiness/thời gian thực thi, khả năng budget và owner quyết định; thay giờ/SLA hoặc cơ chế phải có phê duyệt riêng”. Bài không có bằng chứng để nói consumer đã được cập nhật hoặc đã có lịch mới.

</details>

## Câu hỏi tự kiểm tra

1. “Ready” đang nói về toàn source, một object hay đúng tập snapshot của sản phẩm?
2. Ai cung cấp cutoff và ai chứng minh ảnh nguồn có thể đọc lại?
3. Tại thời điểm quyết định, evidence còn mới hay chỉ là thông điệp cũ được mở lại?
4. Có tác động nào tới target trước khi cổng admission được kiểm không?
5. Trigger lặp, thao tác tay và lịch khác có cùng một ranh giới writer không?
6. Nếu nguồn trễ, cần giữ dữ liệu cũ với nhãn hay ngừng consumer; ai quyết định?
7. Phần nào chỉ được kiểm bằng fixture, phần nào có log/readback runtime phù hợp?

Một câu trả lời “có cơ chế rồi” chưa đủ. Người review cần định nghĩa, nguồn bằng chứng, version và một phản ví dụ cho thấy cổng thực sự chặn điều kiện sai. Đặt giờ sau lúc thường xong có thể là một lựa chọn vận hành hợp lý, nhưng không được trình bày thành bằng chứng readiness.

<details>
<summary>Gợi ý tự đối chiếu bảy câu hỏi</summary>

**Câu 1.** Ready phải gắn với đúng sản phẩm và bộ snapshot bắt buộc, không phải lời xác nhận toàn hệ thống. Trong bài, một ITEM đủ dòng vẫn không thay được HEADER và COMPANY cùng cohort/cut; nhãn xanh của một object không cho phép ghép ảnh khác.

**Câu 2.** Owner nguồn cung cấp định nghĩa cutoff và bằng chứng hoàn tất; người kiểm cần đối chiếu được snapshot hoặc cơ chế giữ ảnh thực sự được hỗ trợ với lần đọc lại. Tên snapshot tự đặt và timestamp lớn nhất không chứng minh coverage, vì vẫn có thể thiếu partition hoặc chứng từ đến muộn.

**Câu 3.** Đánh giá observedAt tại chính instant quyết định, không lấy giờ mở màn hình làm giờ quan sát mới. SourceCut cũ có thể đúng với kỳ đã chốt, nhưng bằng chứng quá tuổi không chứng minh ảnh đó còn đọc được; zero-change cũng cần bằng chứng hoàn tất và quan sát hợp lệ.

**Câu 4.** Không được coi admission là cổng bảo vệ nếu target đã bị ghi trước khi kiểm. Hồ sơ phải chỉ ra ranh giới tác động, scope và cơ chế giữ ảnh/giữ quyền ghi đã được kiểm chứng; hàm thuần trong lab không tự tạo ranh giới này.

**Câu 5.** Mọi đường vào cùng target scope cần được xét trong inventory writer, kể cả thao tác tay và lịch khác. Logical key phát hiện replay đã chứng nhận, còn serialization/claim nguyên tử ngăn hai ứng viên cùng bắt đầu; chỉ gọi admit hai lần không tạo ra bảo đảm đó.

**Câu 6.** Ghi nguồn trễ và phương án có owner nghiệp vụ/vận hành xác nhận: giữ ảnh cũ có nhãn hay dừng consumer tùy hợp đồng và ảnh hưởng. Không im lặng đổi cutoff, tự nới deadline hoặc phát hành ảnh dở; cơ chế scheduler không tự quyết chính sách phục hồi.

**Câu 7.** Fixture kiểm quyết định và phép đối chiếu trên đầu vào tổng hợp; runtime phải có lịch/owner/consent, log đúng run và child task, trạng thái writer, readback và bằng chứng consumer/audience phù hợp. PASS oracle không xác nhận các điều kiện tenant, độ bền dữ liệu hoặc công bố thực tế.

</details>

## Checklist nghiệm thu

- [ ] Phiếu lịch có vùng kinh doanh, instant UTC và preview đối chiếu; không chỉ ghi chuỗi cron hoặc giờ máy.
- [ ] Tách rõ lịch đề xuất 01:50 với năm checkpoint lab; phần thăm dò chưa triển khai không được ghi đã vận hành.
- [ ] Phạm vi có system/client/ledger, công ty, kỳ, rule, chain definition và logical run key nhất quán.
- [ ] Chốt đủ HEADER H17, ITEM I17, COMPANY M17 cùng C17/sourceCut; xác minh khả năng đọc lại đúng ảnh.
- [ ] Manifest có expected/observed hợp lệ, COMPLETE, sealed và thứ tự readyAt/observedAt; age không quá 5 phút và không ở tương lai.
- [ ] Owner, quyền, consent và khả năng thực thi điều kiện có bằng chứng riêng; thiếu bằng chứng phải HOLD, không tự đặt cờ true.
- [ ] Kiểm logical key đã certified và inventory writer cùng scope; không dùng plannedEnd hoặc Cancelling làm release.
- [ ] Admission nằm trong cửa sổ inclusive 01:30–02:10; tính work20+reserve5 với hạn consumer02:40 mà không tự gia hạn.
- [ ] So expected–actual hai chiều theo đủ khóa, multiplicity và payload; phát hiện được R03 bằng 0 và cặp R09/R10 bù tổng.
- [ ] Giữ riêng các tổng VND/USD minor, số dòng và công ty; không cộng currency hoặc bỏ dòng ngoài scope để làm PASS.
- [ ] Hồ sơ còn WAIT/HOLD trước đó, nhánh nguồn trễ, writer chưa release và yêu cầu phục hồi có owner; không ghi đè lịch sử.
- [ ] Kết luận tách admission, data, actual deadline và publication/consumer; ghi NOT_EXECUTED/NOT_OBSERVED cho phần runtime chưa có bằng chứng.

## 10. Kết luận

Đặt lịch có điều kiện là nối được **thời gian ứng viên → bằng chứng nguồn → admission → kết quả → quyền công bố**, chứ không phải chọn một giờ muộn. Hợp đồng phải nói rõ trường hợp chưa ready, quá hạn, thiếu bằng chứng và writer chưa kết thúc. Chỉ nâng cohort đã chứng nhận sau khi đủ dữ liệu cùng ảnh được đối chiếu; không dùng trạng thái xanh, count hay một tổng tiền thay toàn bộ chuỗi đó.

Trong bài, các phép tính và oracle chứng minh chính sách SCHED08_V1 trên dữ kiện tổng hợp. Không có lịch, task chain, connection hoặc thao tác SAP nào được tạo/chạy. Để áp dụng thật vẫn cần xác minh khả năng sản phẩm theo release, quyền/consent, cơ chế thực thi điều kiện và readback tại đúng consumer.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu SAP chính thức đã đối chiếu ngày **17/12/2026**. Khả năng và nhãn giao diện có thể thay đổi theo release, object, loại space và quyền; cần chọn tài liệu phù hợp môi trường khi triển khai. Cohort C17, manifest, ngưỡng5 phút, cửa sổ01:30–02:10, budget, các nhãn quyết định và oracle đều do bài học thiết kế, không phải SLA hoặc chức năng tự sinh của SAP.

1. [Scheduling Data Integration Tasks](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/scheduling-data-integration-tasks-7fa0762.md): phạm vi scheduling, quyền/owner và điều kiện theo loại đối tượng.
2. [Schedule a Data Integration Task (Simple Schedule)](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/schedule-a-data-integration-task-simple-schedule-7c11059.md): frequency, time zone, date range và preview.
3. [Schedule a Data Integration Task (with Cron Expression)](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/schedule-a-data-integration-task-with-cron-expression-169ba34.md): năm field, cú pháp theo field, chủ lịch và consent.
4. [Monitoring Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-task-chains-4142201.md): run/child-task logs, khác biệt cập nhật, retry và giới hạn cancel.
5. [Pause or Resume a Scheduled Task](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/pause-or-resume-a-scheduled-task-5eb55cb.md): giữ định nghĩa lịch khi pause và phạm vi các lần chạy tiếp theo.
6. [Reviewing Task Logs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/reviewing-task-logs-399e52f.md): lịch sử tác vụ, định danh log, trạng thái và giới hạn khả dụng metric.
