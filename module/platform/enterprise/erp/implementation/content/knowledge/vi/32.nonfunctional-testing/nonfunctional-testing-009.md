# Đánh giá kết quả bằng ngưỡng được thống nhất trước khi test

## 1. Mục tiêu và phạm vi

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lựa chọn giải pháp ERP, khảo sát chênh lệch, thiết kế quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Kiểm thử phi chức năng (Non-functional Testing) đánh giá các thuộc tính như hiệu năng, khả năng chịu tải, độ tin cậy, khả năng phục hồi, tính đồng thời, bảo mật và khả năng quan sát của giải pháp.

Kết quả kiểm thử chỉ có ý nghĩa khi tiêu chí và ngưỡng chấp nhận được thống nhất trước khi chạy. Nếu nhóm dự án đợi đến khi có kết quả mới đặt ngưỡng, kết luận có thể bị điều chỉnh theo số liệu thực tế và không còn khách quan. Một phép thử mất 4 giây không thể tự được gọi là nhanh hoặc chậm nếu chưa xác định SLA, tải, dữ liệu, môi trường và cách đo.

Bài học này hướng dẫn:
- Chuyển yêu cầu phi chức năng thành tiêu chí có thể đo.
- Chọn ngưỡng, đơn vị, cách đo, cửa sổ quan sát và điều kiện test.
- Phân biệt target, threshold, tolerance và baseline.
- Đánh giá latency, throughput, concurrency, error rate và thời gian phục hồi.
- Đánh giá tính đúng đắn khi retry, timeout, duplicate và cập nhật đồng thời.
- Xác định bằng chứng, trạng thái Pass/Fail/Blocked và cách xử lý kết quả chưa rõ.
- Áp dụng các ngưỡng và dữ kiện thực hành PO-4711 mà không tự tuyên bố một phép thử đã đạt khi chưa có số đo.

## 2. Vì sao phải thống nhất ngưỡng trước khi test?

Ngưỡng chấp nhận là ranh giới đã được chủ sở hữu nghiệp vụ/kỹ thuật phê duyệt để kết luận một thuộc tính có đáp ứng yêu cầu hay không.

Ví dụ:
- “API phản hồi nhanh” chưa thể kiểm thử.
- “P95 end-to-end response time không quá 3 giây tại tải ổn định 20 request/giây, trên môi trường và bộ dữ liệu đã chốt” là một tiêu chí có thể đo.
- “Không tạo đơn trùng” cần định nghĩa khóa nghiệp vụ, phạm vi đối tác, số đơn mong đợi và bằng chứng tại hệ thống đích.
- “Hệ thống phục hồi tốt” cần có mục tiêu thời gian phục hồi, mức mất dữ liệu chấp nhận được và bước xác nhận trạng thái sau recovery.

Ngưỡng phải được chốt trước khi chạy để:
1. Người thực hiện biết chính xác điều kiện cần đạt.
2. Người xác nhận có căn cứ độc lập để đánh giá.
3. Các lần chạy có thể so sánh được.
4. Kết quả không bị diễn giải tùy ý sau khi nhìn số liệu.
5. Quyết định go/no-go phản ánh rủi ro đã được chấp nhận.

## 3. Phân biệt target, threshold, tolerance và baseline

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Target | Mức mục tiêu mong muốn. | P95 mục tiêu 2 giây. |
| Acceptance threshold | Ranh giới đạt/không đạt đã duyệt. | P95 không quá 3 giây. |
| Tolerance | Sai lệch cho phép đối với giá trị hoặc phép đối chiếu. | Chênh lệch làm tròn trong giới hạn kế toán đã phê duyệt. |
| Baseline | Kết quả tham chiếu để so sánh. | P95 của phiên bản trước ở cùng tải và cùng dữ liệu. |
| Guardrail | Điều kiện an toàn không được vi phạm. | Không có duplicate order hoặc mất giao dịch. |
| SLO/SLA | Mục tiêu chất lượng dịch vụ hoặc cam kết vận hành. | 99,9% request thành công trong kỳ đo theo định nghĩa. |

Không dùng baseline thay cho threshold nếu baseline hiện tại vốn đã không đạt yêu cầu. Không coi target nội bộ là điều kiện nghiệm thu nếu chưa được chủ sở hữu chấp thuận. Một số thuộc tính có guardrail tuyệt đối: tạo hai đơn cho một yêu cầu lặp là Fail dù latency rất thấp.

## 4. Xây dựng bộ tiêu chí đo lường

Mỗi tiêu chí phi chức năng nên có các thành phần:

1. **Thuộc tính:** performance, reliability, concurrency, recovery, security hoặc observability.
2. **Đối tượng đo:** API, iFlow, ERP transaction, database, message queue hoặc quy trình đầu-cuối.
3. **Workload:** số người dùng, request/giây, kích thước payload, tỷ lệ đọc/ghi và phân bố dữ liệu.
4. **Điều kiện môi trường:** build, cấu hình, tài nguyên, endpoint, network, database và dữ liệu.
5. **Metric:** latency, throughput, error rate, CPU, memory, queue age hoặc duplicate count.
6. **Ngưỡng:** giá trị và phép so sánh chính xác, ví dụ ≤, ≥, bằng tuyệt đối.
7. **Cửa sổ đo:** thời gian warm-up, steady-state, peak, soak và drain.
8. **Bằng chứng:** raw result, dashboard, log, trace, query và test run ID.
9. **Owner:** người phê duyệt ngưỡng và người xác nhận kết quả.
10. **Quy tắc quyết định:** Pass, Fail, Blocked hoặc Inconclusive.

Mẫu mô tả:

> Trong môi trường [environment/build], với workload [profile] và dữ liệu [dataset/version], đo [metric] tại [measurement point] trong [window]. Kết quả đạt khi [threshold] và không vi phạm [guardrails]. Lưu [evidence] để reviewer kiểm tra.

## 5. Chọn metric phù hợp

| Thuộc tính | Metric thường dùng | Ý nghĩa |
|---|---|---|
| Response time | P50, P90, P95, P99, max | Thời gian phản hồi theo phân vị. |
| Throughput | Requests/transactions per second | Số yêu cầu hoàn thành trong một đơn vị thời gian. |
| Error rate | Failed requests / total requests | Tỷ lệ lỗi theo định nghĩa. |
| Concurrency | Active users/in-flight requests | Số phiên hoặc yêu cầu đồng thời. |
| Availability | Successful service time / scheduled time | Mức sẵn sàng trong cửa sổ đo. |
| Recovery | RTO, RPO, recovery completion time | Thời gian khôi phục và mức mất dữ liệu. |
| Queue health | Queue depth, oldest message age | Mức tồn đọng và tuổi message cũ nhất. |
| Data integrity | Duplicate count, missing count, mismatch amount | Tính đầy đủ, duy nhất và đúng của dữ liệu. |
| Resource | CPU, memory, I/O, connection pool | Tài nguyên hệ thống trong tải. |
| Security | Unauthorized success count, policy violation | Số lần truy cập/hành động trái quyền thành công. |

Không chỉ dùng average latency. Trung bình có thể che các request chậm ở đuôi phân phối. Với hệ thống ERP tương tác, P95/P99 thường hữu ích hơn để đánh giá trải nghiệm người dùng. Với xử lý batch, throughput, thời gian hoàn tất và queue drain có thể quan trọng hơn latency của một request.

## 6. Xác định workload và điều kiện đo

Trước performance test phải thống nhất:
- Số lượng virtual users hoặc concurrent sessions.
- Request rate và cách tăng tải.
- Tỷ lệ create/read/update/query/retry.
- Payload size và số dòng trên mỗi đơn.
- Phân bố key mới và key lặp.
- Dữ liệu nền và kích thước database.
- Thời gian warm-up và steady-state.
- Peak duration và soak duration.
- Network path, endpoint và cấu hình tài nguyên.
- Tác vụ nền chạy đồng thời như batch, replication và report refresh.

Không so sánh hai lần chạy nếu workload, dataset, build hoặc tài nguyên khác nhau mà không giải thích. Ghi rõ load generator có đủ tài nguyên hay đang trở thành bottleneck.

## 7. Đo latency và throughput đúng cách

Latency phải có điểm bắt đầu/kết thúc rõ ràng. Với luồng tạo đơn:
- Bắt đầu khi gateway nhận request hợp lệ.
- Kết thúc khi có kết quả nghiệp vụ có thể xác minh, chẳng hạn số đơn đích hoặc trạng thái cuối theo hợp đồng.
- Không dừng đo ở lúc trả ACK kỹ thuật nếu đơn chưa được tạo/đối chiếu.
- Ghi riêng thời gian từng chặng nếu cần phân tích bottleneck.

Throughput nên đếm số yêu cầu hoặc giao dịch **hoàn tất thành công**, không chỉ số request đã gửi. Với request retry, báo riêng tổng attempt, số khóa nghiệp vụ duy nhất, số kết quả thành công và số yêu cầu chưa rõ trạng thái.

P95 là giá trị mà 95% quan sát có latency nhỏ hơn hoặc bằng. P99 thể hiện phần đuôi chậm hơn. Cần nêu cách tính percentile, số mẫu, cách loại warm-up và cách xử lý timeout. Không loại timeout khỏi mẫu để làm đẹp P95 nếu timeout thuộc trải nghiệm thực tế; phải báo riêng timeout và đưa vào tiêu chí error/latency theo quy ước đã duyệt.

## 8. Định nghĩa error rate và lỗi nghiệp vụ

Không phải mọi HTTP 4xx đều là lỗi hệ thống. Một request không hợp lệ bị từ chối đúng hợp đồng có thể là kết quả thành công của negative test. Ngược lại, HTTP 200 nhưng tạo sai đơn hoặc tạo duplicate là lỗi nghiệp vụ.

Phân loại tối thiểu:
- Transport/network failure.
- Timeout/unknown outcome.
- Technical 5xx hoặc middleware failure.
- Validation rejection theo hợp đồng.
- Business rejection theo rule.
- Duplicate detection.
- Conflict/stale version.
- Data mapping/target posting error.
- Security/authorization denial.
- Successful business completion.

Báo riêng tỷ lệ lỗi kỹ thuật, tỷ lệ business rejection dự kiến, tỷ lệ unexpected business failure và số yêu cầu Unknown. Không gộp mọi response khác 2xx thành một error rate nếu hợp đồng dùng 4xx cho các rejection hợp lệ.

## 9. Reliability và idempotency

Độ tin cậy của tích hợp không chỉ là dịch vụ luôn trả lời. Hệ thống cần giữ đúng tác động nghiệp vụ khi mất phản hồi, retry, message lặp hoặc process restart.

Với lệnh tạo đơn, xác định:
- Business key ổn định của yêu cầu.
- Message ID riêng cho mỗi lần truyền.
- Correlation ID nối request, middleware và chứng từ đích.
- Quy tắc so nội dung đã chuẩn hóa.
- Quy tắc trả lại kết quả cũ khi nhận cùng yêu cầu.
- Quy tắc conflict khi cùng khóa nhưng payload thay đổi.
- Cách xử lý khi không tra cứu được trạng thái tại đích.
- Cách xử lý khi phản hồi đến muộn.

Không dùng riêng PO number, message ID hoặc tổng tiền làm business key. Message ID phân biệt lần truyền; business key xác định nghĩa vụ/tác vụ nghiệp vụ. Một đối tác khác có thể dùng cùng số PO mà vẫn là một yêu cầu độc lập.

## 10. Concurrency và kiểm soát tranh chấp

Khi hai request cùng lúc dùng một business key, cần kiểm tra tại hệ thống đích có tạo trùng hay không. Khóa trong bộ nhớ của một iFlow hoặc một instance middleware không đủ chứng minh toàn hệ thống chỉ tạo một chứng từ; request có thể đến instance khác hoặc khóa hết hạn.

Với cập nhật đồng thời, dùng optimistic concurrency/version check nếu giao diện hỗ trợ:
- Người sửa đọc version V1.
- Người thứ nhất lưu thay đổi, đích chuyển sang V2.
- Người thứ hai gửi thay đổi dựa trên V1.
- Hệ thống phải từ chối stale version hoặc yêu cầu tải lại.
- Không tự ghi đè V2 bằng dữ liệu cũ.

Đo cả số lần cập nhật thành công, conflict được phát hiện, duplicate được ngăn và dữ liệu cuối tại đích. Một thông báo conflict đúng quy tắc có thể là Pass.

## 11. Recovery, timeout và trạng thái chưa xác định

Timeout không chứng minh giao dịch thất bại. Nếu ERP/SAP đã ghi chứng từ nhưng middleware mất phản hồi, gửi lại một lệnh tạo mới có thể sinh chứng từ trùng.

Quy trình đo:
1. Ghi thời điểm gửi và request/message ID.
2. Ghi nhận timeout tại điểm quan sát đã định.
3. Tra cứu trạng thái theo business key ở hệ thống đích.
4. Nếu chứng từ tồn tại, liên kết lại và trả kết quả tương ứng.
5. Nếu chưa xác định, giữ trạng thái pending/inquiry.
6. Chỉ retry hoặc tạo mới theo hợp đồng sau khi xác minh.
7. Khi phản hồi muộn đến, bảo đảm không tạo tác động lần hai.

Định nghĩa trước thời gian inquiry, số lần truy vấn, trạng thái sau khi hết số lần và quy trình bàn giao. Không để tác vụ nền và nhân viên cùng xử lý một yêu cầu Unknown mà không có khóa điều phối.

## 12. Queue, retry và drain

Với tích hợp bất đồng bộ, đo:
- Queue depth theo thời điểm.
- Tuổi message lâu nhất.
- Tốc độ nhận và tốc độ xử lý.
- Retry count và backoff.
- Dead-letter count.
- Số message đang pending/unknown.
- Thời gian drain sau khi dừng gửi.
- Tỷ lệ message hoàn tất và lỗi có thể khôi phục.

Queue depth có thể tăng tạm thời trong burst nhưng cần có giới hạn và thời gian drain. Một hệ thống không được coi là đạt chỉ vì nhận được toàn bộ message; cần xác minh các message đã tạo đúng chứng từ đích và không mất/trùng.

## 13. Security và authorization trong phép thử phi chức năng

Kiểm thử tải hoặc concurrency không được bỏ qua quyền truy cập. Các tiêu chí cần gồm:
- User chỉ tạo/sửa/xem dữ liệu trong phạm vi đối tác/tổ chức được cấp.
- User chỉ đọc không thể sửa.
- User không được duyệt không thể phê duyệt thay đổi.
- Request lặp không vượt qua kiểm tra quyền ở lần tiếp theo.
- Credential, token và payload nhạy cảm không bị ghi vào log không bảo vệ.
- Audit ghi đúng actor, timestamp, business key và kết quả.

Đo số lần truy cập trái quyền thành công; ngưỡng chấp nhận thường là **0**. Một request bị từ chối theo policy là kết quả đúng, không phải lỗi availability.

## 14. Observability và chất lượng bằng chứng

Để đánh giá được ngưỡng, cần có log, metric và trace nhất quán:
- Business key, message ID và correlation ID.
- Partner/source system và target system.
- Request received, target commit và response timestamps.
- Retry count, status, rejection reason và duplicate decision.
- Target document ID.
- Latency theo từng chặng.
- Queue age, backlog, dead-letter và error class.
- Resource utilization.
- Version/build/configuration.

Không log thông tin tài khoản, secret hoặc dữ liệu cá nhân không cần thiết. Dùng masking/tokenization và phân quyền truy cập log. Đồng bộ thời gian giữa các hệ thống để có thể so sánh timestamp; ghi timezone và nguồn thời gian.

## 15. Quy tắc kết luận kết quả

| Kết quả | Điều kiện |
|---|---|
| PASS | Tất cả threshold và guardrail bắt buộc đạt; bằng chứng đầy đủ. |
| FAIL | Một hoặc nhiều threshold/guardrail bắt buộc không đạt trong điều kiện test hợp lệ. |
| BLOCKED | Không thể chạy do môi trường, quyền, dữ liệu hoặc phụ thuộc chưa sẵn sàng. |
| INCONCLUSIVE | Đã chạy nhưng dữ liệu đo không đủ tin cậy để kết luận, ví dụ clock skew hoặc load generator quá tải. |
| NOT RUN | Chưa thực hiện. |
| PASS WITH APPROVED EXCEPTION | Có sai lệch được đánh giá và chấp nhận đúng thẩm quyền, không vi phạm guardrail bắt buộc. |

Không chuyển INCONCLUSIVE thành PASS bằng cách bỏ mẫu lỗi. Phải sửa phương pháp đo và chạy lại. Không chấp nhận ngoại lệ cho guardrail an toàn như duplicate financial posting, unauthorized access hoặc mất dữ liệu không thể phục hồi nếu chính sách cấm.

## 16. Ngưỡng phải được duyệt bởi đúng owner

| Loại ngưỡng | Owner đề xuất/phê duyệt |
|---|---|
| Business correctness và duplicate | Process Owner / Business Owner |
| API/interface latency và throughput | Integration/Architecture Owner |
| ERP transaction performance | Application/Technical Owner |
| Database/resource ceiling | Platform/DBA/Infrastructure Owner |
| Availability, RTO/RPO | Service Owner / Operations / Business Continuity |
| Security/SoD | Security Owner / Control Owner |
| Data reconciliation | Data Owner / Finance Controller |
| User experience | Business Process Owner / Product Owner |

Test Lead quản lý kế hoạch và kết quả nhưng không tự quyết định mọi ngưỡng chuyên môn. Ngưỡng phải có version, ngày hiệu lực và phê duyệt trước khi chạy.

## 17. Thiết kế test plan và test run

Test plan cần ghi:
- Test objective và requirement/NFR ID.
- Metric, threshold, guardrail và owner.
- Environment, build, configuration và endpoint.
- Dataset, business keys và trạng thái ban đầu.
- Workload profile, concurrency và duration.
- Warm-up, measurement window và drain period.
- Monitoring, clock synchronization và load generator.
- Người thực hiện, reviewer và approver.
- Điều kiện dừng khẩn cấp.
- Evidence location và quy tắc lưu giữ.
- Cách reset giữa các nhánh độc lập.

Mỗi run có ID riêng. Không ghi đè kết quả run trước khi thay đổi cấu hình hoặc sửa lỗi. Nếu workload thay đổi, phải ghi rõ và không so sánh trực tiếp như thể điều kiện giống nhau.

## 18. PO-4711: hợp đồng nghiệp vụ và ngưỡng đúng đắn

Bộ thực hành **don-gui-lai** mô phỏng ngày 18/06/2026, giờ Việt Nam. Đối tác A gửi đơn mua tới công ty bán VN01. Phía SAP nhận kết quả dưới dạng sales order. Khóa yêu cầu gồm:
- Hệ thống nguồn EXT.
- Đối tác.
- Tổ chức bán VN01.
- Loại thao tác tạo.
- Số PO.

Mã thông điệp phân biệt từng lần truyền. Nội dung được so sau khi chuẩn hóa số lượng, đơn vị và thứ tự dòng.

Dữ liệu PO-4711:
- Dòng 10, mã M1: 3 chiếc × 100.000 đồng = 300.000 đồng.
- Dòng 20, mã M2: 5 chiếc × 80.000 đồng = 400.000 đồng.
- Tổng: 700.000 đồng, không thuế.
- A mua cho A-01; B mua cho B-01.
- Đường trả kết quả phải khớp hồ sơ đối tác đã xác minh.

Ngưỡng đúng đắn của ca chính:
- Sau các lần gửi lặp của A: đúng **một** đơn SO-8101, hai dòng, 8 chiếc và 700.000 đồng.
- B dùng cùng số PO nhưng đối tác khác: tạo đơn riêng SO-8102; A không được nhận số đơn của B.
- A3 đổi M2 từ 5 lên 6 với cùng khóa tạo: trả conflict, không tạo đơn mới và không sửa đơn đã tạo.
- Nếu không xác minh được trạng thái tại đích: giữ yêu cầu chờ đối chiếu, không mặc định thất bại.

Đây là guardrail nghiệp vụ có kết quả chính xác, không phải tolerance theo phần trăm. Một đơn trùng hoặc nhầm đối tác là Fail dù latency đạt.

## 19. Đánh giá timeout và gửi lại trong ca chính

| Giờ | Sự kiện | Ngưỡng/kết quả bắt buộc |
|---|---|---|
| 09:00:00 | A gửi MSG-A1 cho PO-4711 | Lưu business key và COR-A. |
| 09:00:02 | SAP lưu SO-8101 rồi mất phản hồi | Đích có một đơn; bên gửi chưa biết kết quả. |
| 09:00:10 | A gửi MSG-A2 cùng nội dung | Tra cứu theo business key, liên kết SO-8101 và trả đúng số đơn. |
| 09:00:12 | Kết quả A1 về muộn | Giữ một kết quả cuối, lưu lịch sử hai lần truyền, không tạo thêm đơn. |
| 09:01:00 | B gửi MSG-B1 cùng PO nhưng đối tác B | Tạo SO-8102 và COR-B; không trả SO-8101 cho B. |
| 09:02:00 | A gửi MSG-A3 đổi M2 thành 6 | Trả conflict theo hợp đồng; không tăng đơn và không sửa số lượng. |

Ngưỡng đo:
- Số đơn của A sau A1/A2/A1-response: 1.
- Số dòng của SO-8101: 2.
- Số lượng: 8 chiếc.
- Giá trị: 700.000 đồng.
- Số đơn của B: 1 đơn độc lập SO-8102.
- Tổng số đơn của A và B: 2; tổng số lượng 16 chiếc; tổng giá trị 1.400.000 đồng.
- A3: không tạo thêm đơn, không thay đổi M2 từ 5 lên 6.

Đo riêng thời gian phản hồi của A2, thời gian tra cứu, thời gian commit và thời gian trả kết quả. PRACTICE_CONTEXT không quy định SLA latency cho ca chính; không tự đặt một ngưỡng nghiệm thu rồi trình bày như dữ kiện đã được phê duyệt. Owner phải chốt SLA trước khi chạy.

## 20. Nhánh thử độc lập: gửi đồng thời

Reset trạng thái trước khi chạy nhánh này. Hai request của A cùng gửi tới khi chưa có đơn. Tạo tranh chấp có kiểm soát; một lượt có thể tạo đơn, lượt kia phải chờ hoặc tra cứu lại.

Ngưỡng đúng đắn:
- Số đơn đích được tạo cho cùng business key: **1**.
- Không mất yêu cầu; lượt còn lại nhận hoặc truy vấn được kết quả của đơn đã tạo.
- Không trả nhầm đơn giữa hai partner.
- Dừng thử sau khi SAP ghi thành công nhưng trước khi middleware lưu kết quả vẫn phải tìm lại được chứng từ đích.
- Khóa trong bộ nhớ iFlow không được dùng làm bằng chứng duy nhất rằng SAP chưa ghi đơn.

Đo thời gian lock/wait, số conflict, số request retry, số target document và trạng thái cuối. Mỗi run lưu correlation ID và target document ID.

## 21. Nhánh thử độc lập: chấp nhận một phần

Chỉ chạy khi giao diện thử hỗ trợ bổ sung dòng vào đơn đã có. Dùng EDI-12 cho PO-4712 với hai dòng giống cấu trúc PO-4711.

| Giờ | Sự kiện | Kết quả mong đợi |
|---|---|---|
| 10:00 | ACK-12 | Chỉ xác nhận tệp đã tới. |
| 10:02 | ORD-12 | Gắn SO-8201; dòng 10 được nhận 300.000; dòng 20 bị từ chối do thiếu mapping M2. |
| 10:10 | Sửa mapping và gửi bù dòng 20 | Bổ sung riêng 5 chiếc M2 trị giá 400.000 vào SO-8201. |
| Sau đó | Phát lại cùng mã bổ sung | Không tạo dòng thứ ba. |

Ngưỡng đúng đắn:
- Sau ORD-12: đúng một SO-8201, chỉ có dòng 10, giá trị 300.000.
- Sau bổ sung: SO-8201 có đúng hai dòng, tổng 700.000, 8 chiếc.
- Phát lại cùng mã bổ sung: số dòng vẫn là 2; không tăng quantity hoặc amount.
- ACK-12 không được coi là kết quả nghiệp vụ.
- Nếu hợp đồng yêu cầu nguyên đơn, lần gửi đầu không được tạo chứng từ một phần.

Báo riêng số message, số dòng accepted/rejected, thời gian bổ sung và số lần replay. Không cộng nhánh này vào kết quả PO-4711 chính.

## 22. Nhánh thử độc lập: tạm ngừng và inquiry

Reset trước khi chạy. Sau khi mất phản hồi, thử truy vấn kết quả tại các mốc:
- Lần 1 sau 5 giây.
- Lần 2 sau 15 giây.
- Lần 3 sau 30 giây.

Nếu sau lần thứ ba vẫn chưa xác định được kết quả:
- Đưa yêu cầu vào danh sách cần xác minh.
- Bàn giao business key, partner, message IDs, correlation ID, thời điểm gửi và người phụ trách.
- Không tạo một lệnh mới chỉ vì trạng thái khóa tạm hết hạn.
- Không để tác vụ nền và nhân viên cùng xử lý một yêu cầu.
- Thử xóa trạng thái tạm trong simulator để xác minh khả năng tra cứu chứng từ đích.

Ngưỡng: sau ba lần inquiry chưa xác định thì trạng thái phải là pending/manual verification; không được tự đánh dấu failed hoặc retry tạo mới. Đo số lần query, thời gian từng query, tuổi yêu cầu chưa rõ và thời gian bàn giao.

## 23. Nhánh thử độc lập: sự kiện đến sai thứ tự

Reset trước khi chạy. Bản sửa hợp lệ version 2 với 6 chiếc M2 đến trước bản tạo version 1 với 5 chiếc M2. Version 2 phải được duyệt theo quy trình sửa đơn; đây là luồng thay đổi hợp lệ, độc lập với MSG-A3.

Ngưỡng đúng đắn:
- Hệ thống đọc trạng thái gốc hoặc giữ chờ theo hợp đồng.
- Không áp dụng version 1 muộn để làm lùi trạng thái đã cập nhật.
- Phát lại version 2 không tạo tác động lần hai.
- Dừng sau khi API simulator đã cập nhật nhưng trước khi xác nhận thông điệp vẫn phải tra cứu và liên kết kết quả.
- Version 2 chỉ được áp dụng nếu có phê duyệt thay đổi hợp lệ.

Đo sequence/version nhận được, version tại đích, số lần update, conflict và thời gian phục hồi. Không coi version 2 là hợp lệ chỉ vì đến trước; phải kiểm tra quyền và phê duyệt.

## 24. Nhánh thử độc lập: tải và khả năng xử lý

Bộ tải được quy định trong bài thực hành:
- Phát **1.000 yêu cầu tạo** với 1.000 business key khác nhau.
- Sau đó gửi lặp **100 yêu cầu** trong số đó bằng message ID mới.
- Mỗi đơn có cùng hai dòng mẫu: 3 M1 × 100.000 và 5 M2 × 80.000.
- Tổng mỗi đơn: 700.000 đồng.

Ngưỡng kết quả:
- Tổng lượt gửi: **1.100**.
- Số business key duy nhất: **1.000**.
- Số đơn đích: **1.000**.
- Số dòng đích: **2.000**.
- Tổng giá trị: **700.000.000 đồng**.
- Số lần gửi lặp được nhận diện: **100**, không tạo đơn mới.
- P95 end-to-end latency: **không quá 3 giây** ở tải **20 lượt/giây**.
- Sau khi dừng gửi, queue phải drain và mọi kết quả được phân loại trong tối đa **120 giây**.
- Báo riêng lỗi và yêu cầu chưa rõ kết quả; không loại bỏ chúng để làm đẹp số liệu.

Đo từ lúc hệ thống nhận request đến khi có kết quả nghiệp vụ và chứng từ đích có thể xác minh. Báo P50/P95/P99, throughput thành công, error class, timeout, duplicate, queue depth, resource usage và drain duration. Không báo “đạt” nếu thiếu raw measurement hoặc điều kiện tải không đúng 20 lượt/giây.

## 25. Nhánh thử độc lập: hóa đơn mua vào đến trước phiếu nhận

Đây là luồng AP riêng, không liên kết với SO-8101.

- Nhà cung cấp C gửi invoice INV-C trước goods receipt GR-C của PO-C.
- Đơn đặt 4 chiếc, đơn giá 50.000 đồng/chiếc.
- Theo rule bài tập, chỉ xét ghi nhận khi nhận đủ 4 chiếc.
- Khi GR-C đến, kiểm tra lại PO, quantity, price và reference.
- Phát lại INV-C cùng định danh không tạo khoản phải trả lần thứ hai.

Ngưỡng:
- Trước GR-C: invoice ở trạng thái chờ, chưa tạo khoản phải trả được ghi nhận.
- Sau GR-C đủ 4 chiếc: giá trị được xét ghi nhận là 200.000 đồng.
- Sau duplicate INV-C: vẫn chỉ một khoản AP 200.000 đồng.
- Không liên kết INV-C với đơn bán SO-8101.

Đo thời gian chờ, trạng thái match, số invoice posting và số lần duplicate bị ngăn.

## 26. Hai người sửa cùng một đơn: optimistic concurrency

Dùng bản sao SO-8101 sau MSG-A2; tách khỏi nhánh MSG-A3. Theo hợp đồng thử, SUA-1 và SUA-2 được phép sửa; tài khoản XEM chỉ được đọc. Mỗi lần sửa gửi kèm version đã đọc, ví dụ ETag/If-Match nếu API hỗ trợ.

| Lúc | Thao tác | Trạng thái tại đích |
|---|---|---|
| 11:00 | Hai người cùng đọc V1 | 3 M1, 5 M2, tổng 700.000. |
| 11:01 | SUA-1 ghi 6 M2 với V1, mạng mất phản hồi sau khi lưu | V2: 3 M1, 6 M2, tổng 780.000. |
| 11:02 | SUA-2 gửi 4 M2 với V1 | Từ chối phiên bản cũ; giữ V2 và 780.000. |
| 11:03 | SUA-1 tra cứu lại, SUA-2 tải bản mới và bỏ thay đổi cũ | Một đơn, một lần sửa thành công. |
| 11:04 | XEM thử sửa bằng V2 | Từ chối vì thiếu quyền; dữ liệu giữ nguyên. |

Ngưỡng:
- Chỉ một lần cập nhật V1→V2 thành công.
- SUA-2 dùng V1 cũ phải nhận conflict/stale version.
- Giá trị tại đích giữ 780.000 đồng sau thao tác SUA-2.
- XEM không sửa được dữ liệu.
- Không tự động gửi lại thay đổi của SUA-2 bằng version mới.
- Audit thể hiện người sửa, version trước/sau và thời điểm.

Đánh giá riêng concurrency control và authorization. Một response 409 hoặc conflict đúng hợp đồng là kết quả Pass của kịch bản stale update.

## 27. Quy tắc đo tải và đánh giá thống kê

Đối với nhánh tải:
1. Xác minh đồng hồ và timezone giữa load generator, gateway, middleware và SAP.
2. Chạy warm-up riêng, không trộn với cửa sổ đo nếu plan quy định loại trừ.
3. Phát đúng 20 lượt/giây trong profile đã định.
4. Giữ steady-state đủ thời lượng được phê duyệt.
5. Ghi raw latency cho từng request và correlation ID.
6. Tính P50/P95/P99 bằng phương pháp đã thống nhất.
7. Tính throughput từ kết quả nghiệp vụ hoàn tất, không từ số request đã gửi.
8. Sau khi dừng tải, theo dõi queue đến khi drain hoặc hết 120 giây.
9. Đối chiếu 1.000 business key với 1.000 đơn và 2.000 dòng.
10. Báo riêng duplicate, error và unknown outcome.

Nếu load generator đạt giới hạn CPU/network, run không đủ điều kiện kết luận về hệ thống đích. Đánh dấu Inconclusive, ghi rõ nguyên nhân và chạy lại sau khi sửa điều kiện.

## 28. Ma trận ngưỡng thực hành

| Nhánh | Metric/guardrail | Ngưỡng bắt buộc | Cách kết luận |
|---|---|---|---|
| PO-4711 chính | Đơn A | 1 SO-8101, 2 dòng, 8 chiếc, 700.000 | Khớp tuyệt đối. |
| Đối tác B | Phân tách tenant/partner | 1 SO-8102 riêng, không lộ SO-8101 cho B | Khớp tuyệt đối. |
| A3 đổi payload | Conflict | Không tạo đơn, không đổi SO-8101 | Khớp tuyệt đối. |
| Gửi đồng thời | Duplicate create | 1 đơn cho cùng business key | Khớp tuyệt đối. |
| Partial | Dòng bổ sung | 2 dòng, 8 chiếc, 700.000; replay không tăng | Khớp tuyệt đối. |
| Inquiry | Số lần tra cứu | 5, 15, 30 giây; sau lần 3 unresolved thì pending | Theo đúng trình tự. |
| Event reorder | Version | Không lùi version, không áp dụng bản cũ muộn | Khớp tuyệt đối. |
| Load | Request/order/line/value | 1.100 / 1.000 / 2.000 / 700 triệu | Khớp tuyệt đối. |
| Load | P95 | ≤ 3 giây tại 20 lượt/giây | Theo số đo. |
| Load | Queue drain | ≤ 120 giây sau khi dừng gửi | Theo số đo. |
| INV-C | AP posting | 1 khoản 200.000 sau GR đủ 4 chiếc | Khớp tuyệt đối. |
| Concurrent edit | Version | Chỉ một cập nhật V1→V2 thành công | Khớp tuyệt đối. |
| Read-only user | Unauthorized update | 0 lần cập nhật thành công | Bằng 0. |

Không áp dụng ngưỡng P95 của nhánh tải cho mọi nhánh. Không áp dụng kết quả một nhánh độc lập vào ca chính.

## 29. Tiêu chí dừng test và điều kiện an toàn

Dừng run khi:
- Có nguy cơ tạo giao dịch thật ngoài sandbox.
- Duplicate tạo tác động tài chính hoặc chứng từ không thể tự động đảo.
- Dữ liệu giữa đối tác bị lộ hoặc trả nhầm.
- Hệ thống vượt giới hạn tài nguyên an toàn đã phê duyệt.
- Queue/dead-letter tăng không kiểm soát.
- Có dấu hiệu mất dữ liệu hoặc trạng thái không thể khôi phục.
- Load generator hoặc công cụ đo không còn tin cậy.
- Có sai lệch nghiêm trọng giữa dữ liệu nguồn và đích.

Dừng test không đồng nghĩa hệ thống tự động Fail mọi tiêu chí. Ghi run status, thời điểm dừng, trigger, dữ liệu/tác động đã xảy ra và người quyết định. Nếu điều kiện test bị lỗi, có thể là Blocked/Inconclusive; nếu hệ thống vi phạm guardrail, là Fail.

## 30. Evidence package cho mỗi lần chạy

Lưu:
- NFR/Requirement ID và Test Case ID.
- Threshold version và người phê duyệt.
- Environment, build, config, endpoint và dataset.
- Workload profile, request rate, concurrency và duration.
- Run ID, start/end timestamp, timezone.
- Business key, partner, message ID và correlation ID.
- Source request, response và target document ID.
- Raw latency, percentile, throughput, error rate.
- Queue depth, drain time và resource metrics.
- Duplicate/conflict/retry/inquiry decisions.
- Actual result, expected result và trạng thái.
- Defect/exception, owner, retest và reviewer.
- Quyết định chấp nhận hoặc không chấp nhận.

Với PO-4711, evidence phải nối được MSG-A1, MSG-A2, MSG-A1 response muộn, COR-A và SO-8101; tương tự MSG-B1/COR-B/SO-8102. Không chỉ lưu ảnh màn hình số đơn cuối cùng.

## 31. Defect, retest và báo cáo kết quả

Khi threshold không đạt:
1. Giữ nguyên raw data và run ID.
2. Phân loại lỗi: application, integration, database, infrastructure, data, security hoặc measurement.
3. Ghi điều kiện workload và cấu hình chính xác.
4. Xác định phạm vi ảnh hưởng và business risk.
5. Tạo defect, owner và target fix.
6. Sau khi sửa, chạy lại cùng profile để so sánh.
7. Chạy regression cho các guardrail liên quan.
8. Giữ kết quả trước/sau sửa; không xóa run Fail.

Báo cáo phải nêu threshold đã duyệt, actual value, pass/fail, số mẫu, điều kiện đo, giới hạn, bất thường và đề xuất. Không chỉ ghi “Performance: Pass” hoặc “System stable”.

## 32. UAT, NFR sign-off và go/no-go

Trước khi chấp nhận:
- NFR owner đã phê duyệt ngưỡng trước test.
- Workload và môi trường đại diện đúng mục tiêu.
- Metric được đo ở đúng điểm đầu/cuối.
- Kết quả raw có thể truy vết.
- Tất cả guardrail nghiệp vụ đạt.
- P95, throughput và drain đạt ở nhánh tải.
- Duplicate, conflict, event reorder và recovery xử lý đúng.
- Không còn lỗi Critical về dữ liệu, bảo mật hoặc tác động tài chính.
- Exception có owner, deadline và phê duyệt hợp lệ.
- Operations nhận dashboard, alert, runbook và ngưỡng cảnh báo.

Test Lead tổng hợp bằng chứng; Application/Integration/Operations/Security Owner xác nhận phần của mình; Business Owner chấp nhận tác động nghiệp vụ; Change Authority hoặc Steering Committee quyết định go/no-go theo governance.

## 33. Checklist thống nhất ngưỡng trước khi test

- [ ] Mỗi NFR có ID, owner và mục tiêu nghiệp vụ.
- [ ] Metric, đơn vị và measurement point được xác định.
- [ ] Target, threshold, tolerance, baseline và guardrail được phân biệt.
- [ ] Ngưỡng có dấu so sánh và precision rõ.
- [ ] Workload, concurrency, payload và data volume được chốt.
- [ ] Environment, build, endpoint và tài nguyên được ghi.
- [ ] Warm-up, steady-state, soak, peak và drain window được xác định.
- [ ] Timeout, retry, duplicate và unknown outcome có rule.
- [ ] Latency gồm percentile và cách xử lý timeout.
- [ ] Throughput đếm kết quả nghiệp vụ hoàn tất.
- [ ] Queue depth, oldest age và drain được đo.
- [ ] Security và quyền được kiểm tra dưới tải.
- [ ] Dữ liệu đầu vào và trạng thái ban đầu có thể reset.
- [ ] Các nhánh độc lập không cộng dồn.
- [ ] Bằng chứng raw, log, trace và report được lưu.
- [ ] Pass/Fail/Blocked/Inconclusive có quy tắc.
- [ ] Người phê duyệt threshold và người xác nhận kết quả được chỉ định.
- [ ] Kết quả không bị tuyên bố đạt khi thiếu số đo.

**Kết luận:** đánh giá kiểm thử phi chức năng phải dựa trên ngưỡng được thống nhất và phê duyệt trước khi chạy. Ngưỡng cần gắn với metric, workload, môi trường, cửa sổ đo và guardrail nghiệp vụ. Với PO-4711, tính đúng đắn của khóa nghiệp vụ, chống tạo đơn trùng, phân tách đối tác, xử lý timeout, conflict và version là các điều kiện bắt buộc; nhánh tải có ngưỡng định lượng P95 không quá 3 giây ở 20 lượt/giây và drain không quá 120 giây. Chỉ kết luận Pass khi có số đo và bằng chứng đủ tin cậy; khi chưa xác định được trạng thái hoặc điều kiện đo không hợp lệ, phải giữ đúng trạng thái chờ hoặc Inconclusive thay vì suy đoán.
