# Chi phí bản quyền, hạ tầng, triển khai, tích hợp và dữ liệu

## 1. Đặt ngân sách trong bối cảnh triển khai ERP

Một dự án ERP không chỉ mua phần mềm. Doanh nghiệp phải khảo sát quy trình hiện tại, chọn giải pháp, xử lý chênh lệch giữa yêu cầu và chức năng chuẩn, cấu hình phân quyền, kết nối hệ thống đang dùng, làm sạch và chuyển dữ liệu, kiểm thử liên phòng ban, chuyển đổi vận hành và hỗ trợ sau go-live. Nếu chỉ dự toán giá bản quyền, dự án có thể thiếu tiền ngay khi bắt đầu tích hợp hoặc đối soát dữ liệu.

Trong phạm vi dịch vụ **ERP_IMPLEMENTATION**, ngân sách cần phản ánh đủ các hoạt động từ lựa chọn giải pháp đến nghiệm thu và vận hành. Bài này tập trung vào năm nhóm chi phí chính: **bản quyền, hạ tầng, triển khai, tích hợp và dữ liệu**; đồng thời xem xét nhân lực nội bộ, đào tạo, quản trị thay đổi, dự phòng và vận hành vì chúng quyết định tổng chi phí thực tế.

Sau bài học, người học có thể:

- Tách chi phí đầu tư ban đầu, chi phí định kỳ và chi phí nhân lực nội bộ; ước tính tổng chi phí sở hữu (TCO) theo kỳ.
- Đọc báo giá ERP và phát hiện các khoản tính phí chưa rõ phạm vi hoặc có thể phát sinh.
- Ước lượng công sức triển khai, giao diện tích hợp và di chuyển dữ liệu từ các yếu tố tạo chi phí.
- Lập ngân sách theo công việc, đơn vị tính, số lượng, đơn giá, thời điểm phát sinh và mức tin cậy.
- Tính một ví dụ ngân sách ba năm, kiểm tra tác động của thay đổi số người dùng và phạm vi.
- Thiết lập quy trình phê duyệt phát sinh, theo dõi cam kết hợp đồng và dự báo chi phí đến lúc hoàn thành.

## 2. Phân loại chi phí trước khi cộng tổng

**Chi phí một lần** thường phát sinh trong thiết kế và triển khai: khảo sát chênh lệch (fit-gap), cấu hình, phát triển giao diện, chuyển dữ liệu, kiểm thử, đào tạo, cutover. **Chi phí định kỳ** thường bao gồm thuê bao phần mềm, hạ tầng, dịch vụ tích hợp, lưu trữ, giám sát và hỗ trợ vận hành. Một số khoản có cả hai phần, chẳng hạn phí thiết lập cổng tích hợp và phí chạy cổng theo tháng.

Không nên đồng nhất các nhóm sau:

| Góc nhìn | Câu hỏi quản lý | Lưu ý |
|---|---|---|
| Chi tiền thực tế (cash outflow) | Khi nào phải thanh toán cho nhà cung cấp, nhân viên, thuế và phí? | Phục vụ kế hoạch dòng tiền, tiến độ thanh toán. |
| Chi phí kinh tế | Dự án tiêu thụ bao nhiêu nguồn lực kể cả giờ nhân sự hiện hữu? | Bao gồm chi phí cơ hội được quy đổi; không mặc nhiên là khoản chuyển tiền mới. |
| CAPEX/OPEX theo kế toán | Khoản nào được vốn hóa, khoản nào ghi chi phí theo kỳ? | Cần bộ phận tài chính đánh giá theo chính sách và chuẩn mực áp dụng; không tự suy từ tên công việc. |
| Ngân sách được phê duyệt | Trần tiền dành cho phạm vi và rủi ro đã được chấp thuận là bao nhiêu? | Tách phần chi phí dự kiến khỏi quỹ dự phòng chưa sử dụng. |
| Tổng chi phí sở hữu (TCO) | Tổng nguồn lực cần để có và duy trì ERP trong kỳ đánh giá? | Phải quy định ranh giới: hệ thống, pháp nhân, số năm, thuế, nhân lực và lạm phát. |

Công thức đơn giản khi **không chiết khấu dòng tiền**:

```text
TCO(N năm) = Chi phí một lần
           + Tổng chi phí định kỳ trong N năm
           + Các chi phí liên quan khác chưa nằm ở hai nhóm trên
```

Đây là tổng hợp phục vụ lập kế hoạch, không tự động là công thức ghi nhận tài sản hay tính NPV. Khi dùng TCO để so sánh nhà cung cấp, phải giữ **cùng phạm vi, cùng số năm, cùng giả định số người dùng, cùng mức dịch vụ** và cùng cách xử lý chi phí nội bộ, thuế, tỷ giá.

### Bảng danh mục ngân sách ERP

| Nhóm chi phí | Hạng mục thường có | Động lực chi phí | Khoản dễ bị bỏ sót |
|---|---|---|---|
| Bản quyền/thuê bao | Core ERP, module tài chính, bán hàng, kho, mua hàng; phân hệ mở rộng; môi trường thử nghiệm | Loại và số người dùng, module, pháp nhân, giao dịch, thời hạn | Người dùng thời vụ, truy cập API, điều khoản tăng giá, phí gia hạn |
| Hạ tầng | Máy chủ hoặc cloud, cơ sở dữ liệu, mạng, VPN, lưu trữ, sao lưu, DR, monitoring | Môi trường, dữ liệu, tải giao dịch, RTO/RPO, vùng triển khai | Phí truyền dữ liệu, backup dài hạn, test/performance, đường truyền dự phòng |
| Triển khai | Fit-gap, blueprint, cấu hình, phân quyền, tùy chỉnh, PM, UAT, đào tạo, go-live, hypercare | Quy mô quy trình, khoảng cách so với chuẩn, số đơn vị, độ phức tạp thay đổi | Chạy thử liên phòng ban, làm lại sau UAT, tài liệu và bàn giao |
| Tích hợp | CRM, WMS, HRM, ngân hàng, thuế, thương mại điện tử, hệ thống BI | Số luồng và thông điệp, độ phức tạp, tần suất, an toàn, đối soát | Error handling, retry, giám sát, sandbox đối tác, bảo trì API |
| Dữ liệu | Phân tích nguồn, làm sạch, mapping, migration, đối soát, lưu trữ lịch sử | Số nguồn, chất lượng dữ liệu, số đối tượng, độ sâu lịch sử | Dữ liệu chủ trùng, giao dịch đang mở, chuyển đợt cuối, masking |
| Nguồn lực và điều hành | Nhân sự nghiệp vụ, quản lý dự án, bảo mật, tài chính, quản trị thay đổi | Số người × mức tham gia × thời gian | Chi phí cơ hội, thuê thay thế, thời gian chuẩn bị kiểm thử |
| Vận hành sau go-live | Hỗ trợ người dùng, sửa lỗi, nâng cấp, giám sát, thay đổi quy trình | SLA, số lượng ticket, gói hỗ trợ, tần suất nâng cấp | Hết thời gian bảo hành, nâng cấp tích hợp, phục hồi sự cố |

**Quy tắc chống tính trùng:** mỗi dòng trong ngân sách phải có một mã hạng mục và một chủ sở hữu. Nếu hợp đồng triển khai đã bao gồm hai tháng hypercare, không cộng lại phí hypercare của cùng phạm vi. Nếu thuê bao ERP bao gồm máy chủ và backup tiêu chuẩn, chỉ tính thêm hạ tầng thực sự ngoài gói.

## 3. Chi phí bản quyền: đọc cả điều khoản sử dụng lẫn giá

Nhà cung cấp có thể tính phí theo người dùng đặt tên (**named user**), người dùng đồng thời (**concurrent user**), vai trò sử dụng, module, pháp nhân, doanh thu, khối lượng giao dịch, dung lượng hoặc mức tiêu thụ API. Không nên lấy một đơn giá rồi nhân toàn bộ nhân sự nếu nhân viên có quyền và tần suất dùng khác nhau; cũng không nên giả định mọi mô hình đều cho phép chia sẻ tài khoản.

### Các câu hỏi bắt buộc trong bảng báo giá

1. **Đối tượng được cấp quyền:** bao nhiêu người dùng toàn quyền, người dùng hạn chế, thiết bị dùng chung và người dùng tích hợp? Có cơ chế cấp thêm và thu hồi khi chuyển vị trí không?
2. **Phạm vi chức năng:** bản quyền đã bao gồm báo cáo, workflow phê duyệt, quản lý kho nhiều địa điểm, nhiều pháp nhân và tính năng địa phương hóa kế toán/thuế chưa?
3. **Địa điểm và môi trường:** có quyền dùng môi trường phát triển, kiểm thử, UAT và sandbox không? Số lần làm mới dữ liệu và môi trường dự phòng có tính phí không?
4. **Thời điểm bắt đầu:** tính tiền từ khi ký hợp đồng, được cấp tenant hay từ go-live? Thời gian triển khai trước go-live có thể tạo ra chi phí thuê bao trước khi doanh nghiệp khai thác.
5. **Gia hạn và tăng quy mô:** đơn giá thay đổi theo số người dùng, bước giá, kỳ thanh toán, tỷ giá, chỉ số điều chỉnh giá và điều khoản gia hạn ra sao?
6. **Kết thúc hợp đồng:** quy trình trích xuất dữ liệu, định dạng xuất, thời hạn lưu, phí hỗ trợ chuyển sang hệ thống khác và trách nhiệm xóa dữ liệu là gì?

Với SaaS, công thức thuê bao cơ bản là:

```text
Chi phí thuê bao = Số lượng đơn vị có tính phí
                 × Đơn giá mỗi đơn vị trong một kỳ
                 × Số kỳ sử dụng
```

Ví dụ, 120 người dùng có phí **0,45 triệu đồng/người/tháng** trong 36 tháng tạo ra khoản thuê bao `120 × 0,45 × 36 = 1.944 triệu đồng`. Nếu có add-on giá 8 triệu đồng/tháng, thêm `8 × 36 = 288 triệu đồng`. Đây chỉ là **chi phí phần mềm theo giả định**, chưa gồm phí triển khai, hạ tầng phụ trợ, tích hợp và dữ liệu.

Với giấy phép cài đặt tại chỗ (on-premises), bảng dự toán cần tách phí cấp phép ban đầu, phí bảo trì/nâng cấp hằng năm, hạ tầng và đội quản trị. Không kết luận “trả một lần rẻ hơn SaaS” nếu chưa tính nâng cấp phiên bản, thiết bị, bảo mật và nhân lực vận hành trong cùng kỳ.

## 4. Chi phí hạ tầng: ai chịu trách nhiệm cho phần nào?

Trong mô hình SaaS, nhà cung cấp thường quản lý nền tảng ERP theo hợp đồng, nhưng doanh nghiệp vẫn có thể phải chi cho kết nối mạng, định danh tập trung (SSO), đồng bộ dữ liệu, công cụ giám sát riêng, lưu trữ bản xuất dữ liệu, dịch vụ dự phòng hoặc môi trường tích hợp. Trong mô hình self-hosted/on-premises, doanh nghiệp thường chịu thêm chi phí máy chủ, hệ điều hành, cơ sở dữ liệu, backup, hệ thống dự phòng, vận hành và thay thế phần cứng.

| Thành phần | SaaS thường gặp | On-premises/private cloud thường gặp |
|---|---|---|
| Ứng dụng ERP lõi | Nằm trong gói thuê bao theo hợp đồng | Cài đặt, vận hành và nâng cấp theo phân công trong hợp đồng |
| Compute, database, storage lõi | Có thể đã được nhà cung cấp gộp giá, cần kiểm tra quota | Phải định cỡ, mua/thuê và vận hành |
| Mạng, kết nối chi nhánh | Internet, VPN, private link, độ trễ và đường dự phòng | Tương tự, thường thêm đường nội bộ tới trung tâm dữ liệu |
| Sao lưu và phục hồi | Kiểm tra tần suất, thời gian lưu, hỗ trợ khôi phục và phí phát sinh | Tự xây lịch sao lưu, kiểm thử restore, site DR |
| Tích hợp và giám sát | Có thể cần nền tảng trung gian, log, alert ngoài gói | Thiết kế và vận hành đầy đủ các thành phần |
| Môi trường non-production | Số lượng và mức cô lập theo hợp đồng | Tự cấp tài nguyên cho DEV/TEST/UAT/PERF |

**RTO** là thời gian mục tiêu khôi phục dịch vụ sau sự cố; **RPO** là lượng dữ liệu tối đa có thể mất tính theo độ lệch thời gian tại điểm phục hồi. Ví dụ, RTO 4 giờ và RPO 15 phút có thể đòi hỏi kiến trúc và chi phí khác hẳn RTO 24 giờ/RPO 24 giờ. Hai con số phải được thỏa thuận với chủ quy trình và đối chiếu SLA của nhà cung cấp; không tự đặt theo khả năng công nghệ.

Để ước lượng hạ tầng, cần dự kiến số giao dịch giờ cao điểm, tỷ lệ tăng trưởng dữ liệu, dung lượng chứng từ đính kèm, số môi trường, thời hạn lưu trữ, nhu cầu báo cáo và mục tiêu khôi phục. Đặc biệt rà phí truyền dữ liệu ra (egress), bản sao backup nhiều vùng, log giữ dài ngày và tải đồng bộ ban đêm; những khoản nhỏ theo tháng có thể lớn trong ba hoặc năm năm.

## 5. Chi phí triển khai: bóc từ sản phẩm bàn giao

Gói triển khai có giá cố định chưa chắc cố định về **phạm vi**. Doanh nghiệp cần bảng phân rã công việc (WBS) và điều kiện nghiệm thu cho từng phần.

| Gói công việc | Sản phẩm bàn giao để dự toán và nghiệm thu | Yếu tố tăng công |
|---|---|---|
| Khởi động, khảo sát và fit-gap | Danh mục quy trình hiện tại, yêu cầu, quyết định dùng chuẩn hay tùy chỉnh, backlog gap có ưu tiên | Quy trình khác nhau ở từng chi nhánh, yêu cầu chưa thống nhất |
| Thiết kế giải pháp/blueprint | Luồng nghiệp vụ liên phòng ban, danh mục master data, ma trận phân quyền, thiết kế kiểm soát | Nhiều pháp nhân, nhiều loại giao dịch, yêu cầu tuân thủ đặc thù |
| Cấu hình | Thiết lập tổ chức, phân hệ, thuế, kho, kế toán, workflow và tham số | Số biến thể quy trình, số mô hình hạch toán |
| Tùy chỉnh có kiểm soát | Đặc tả, code/config mở rộng, unit test, tài liệu nâng cấp | Logic đặc thù, ảnh hưởng báo cáo và tính tương thích phiên bản |
| SIT và UAT | Bộ kịch bản đầu-cuối, biên bản kiểm thử, defect log và kết quả khắc phục | Phụ thuộc nhiều hệ thống, số lượng vai trò dùng |
| Đào tạo và quản trị thay đổi | Tài liệu theo vai trò, lịch đào tạo, người dùng nòng cốt, truyền thông | Số địa điểm, ca làm việc, mức độ thay đổi thói quen |
| Cutover và hypercare | Runbook, lần chạy thử chuyển đổi, kế hoạch quay lui nếu khả thi, nhật ký hỗ trợ, điều kiện bàn giao | Thời gian dừng ngắn, nhiều dữ liệu đang mở, số điểm triển khai |

**Cách tính dự toán công sức:**

```text
Chi phí dịch vụ một gói = Tổng (số ngày công theo vai trò × đơn giá vai trò)
                        + chi phí ngoài ngày công được xác nhận
```

Ví dụ, công việc thiết kế phân quyền cần 12 ngày chuyên gia nghiệp vụ ở 5 triệu/ngày và 8 ngày chuyên gia bảo mật ở 6 triệu/ngày: `12 × 5 + 8 × 6 = 108 triệu đồng`. Cần xác định đơn giá đã bao gồm quản lý dự án, đi lại, thuế và thời gian chỉnh sửa sau nghiệm thu hay chưa.

Hợp đồng **fixed price** có lợi về khả năng dự toán khi phạm vi và điều kiện nghiệm thu rõ. Hợp đồng **time & materials** linh hoạt hơn nhưng cần giới hạn ngân sách, báo cáo tiêu hao ngày công và điểm quyết định phạm vi. Hợp đồng có thể pha trộn: cấu hình lõi giá cố định, tích hợp đặc thù theo khối lượng, thay đổi phát sinh theo phiếu yêu cầu (change request).

Không dùng tỷ lệ “cấu hình = x% giá bản quyền” như quy tắc cứng. Hai dự án có số người dùng tương đương có thể khác xa về thiết kế quy trình, dữ liệu, tích hợp và khả năng dùng chức năng chuẩn.

## 6. Tích hợp: dự toán theo từng luồng dữ liệu, không chỉ theo số hệ thống

“Kết nối ERP với CRM” chưa đủ để báo giá. Cùng một cặp hệ thống có thể có nhiều luồng: đồng bộ khách hàng, tạo đơn bán, cập nhật trạng thái giao hàng, hoàn tiền và đối chiếu công nợ. Chi phí chịu ảnh hưởng bởi số chiều truyền, tần suất, cấu trúc dữ liệu, độ tin cậy và xử lý lỗi.

### Hồ sơ dự toán cho một giao diện

| Trường cần xác định | Ví dụ minh họa |
|---|---|
| Nguồn → đích | CRM → ERP |
| Đối tượng dữ liệu | Đơn bán đã xác nhận |
| Chiều và tần suất | Một chiều, gần thời gian thực |
| Khối lượng | 10.000 đơn/ngày, đỉnh 2.000 đơn/giờ |
| Cách truyền | API/Webhook qua cổng tích hợp |
| Bảo mật | OAuth, TLS, phân quyền dịch vụ, quản lý secrets |
| Kiểm soát | Mã giao dịch duy nhất, chống tạo trùng, kiểm tra tính hợp lệ, đối soát cuối ngày |
| Ngoại lệ | Retry có giới hạn, hàng đợi lỗi, cảnh báo, thao tác phát lại |
| Chịu trách nhiệm | Chủ CRM về sự kiện nguồn; chủ ERP về ghi nhận; đội tích hợp về truyền nhận |
| Kiểm thử | Bản ghi đúng, sai định dạng, timeout, ghi lặp, mất kết nối, xử lý đồng thời |

Chi phí một giao diện thường gồm phân tích hợp đồng dữ liệu, mapping, xây API hoặc adapter, kiểm thử với hệ thống đối tác, bảo mật, giám sát, tài liệu vận hành và sửa lỗi. Chi phí định kỳ có thể là iPaaS/API gateway, số lời gọi, queue, lưu log, phí đối tác và bảo trì khi phiên bản API thay đổi.

Trong các luồng tài chính, cần đối soát **số lượng và số tiền** hai đầu. Ví dụ, 1.000 hóa đơn gửi thành công qua API chưa đủ để kết luận 1.000 hóa đơn đã được ERP ghi nhận đúng: phải kiểm tra mã tham chiếu, trạng thái hạch toán, đơn vị tiền, thuế và bản ghi thất bại hoặc trùng. **Idempotency** (xử lý lặp cùng yêu cầu mà không tạo thêm nghiệp vụ ngoài ý muốn) và cơ chế phát lại sau lỗi là yêu cầu cần dự toán ngay, không coi là phần nâng cao miễn phí.

Nếu triển khai theo giai đoạn, giữ danh sách giao diện “bắt buộc tại go-live”, “chạy thủ công có kiểm soát tạm thời” và “triển khai ở giai đoạn sau”; ghi chi phí và rủi ro tác nghiệp tạm thời của từng lựa chọn.

## 7. Dữ liệu: làm sạch và đối soát thường tốn công hơn thao tác nạp

Di chuyển dữ liệu ERP gồm lựa chọn phạm vi, đánh giá chất lượng, chuẩn hóa mã, mapping, làm sạch, xây quy tắc chuyển đổi, chạy thử nhiều vòng, xác nhận và chuyển dữ liệu lần cuối. Chỉ đo bằng số GB hoặc số bản ghi dễ đánh giá thấp công sức nghiệp vụ.

### Bóc tách phần việc dữ liệu

| Hạng mục | Đầu ra cần có | Câu hỏi tạo chi phí |
|---|---|---|
| Khảo sát nguồn và profiling | Danh mục hệ thống, bảng dữ liệu, chất lượng, chủ dữ liệu | Bao nhiêu nguồn? Có định nghĩa và khóa tham chiếu nhất quán không? |
| Master data | Danh mục khách hàng, nhà cung cấp, vật tư, tài khoản, kho đã chuẩn hóa | Bao nhiêu bản ghi trùng, mã không đồng nhất, thuộc tính thiếu? |
| Giao dịch đang mở | Đơn mua, đơn bán, công nợ, tồn kho, công việc chưa hoàn tất | Mốc cutover là thời điểm nào? Ai xử lý giao dịch phát sinh sát giờ đóng băng? |
| Dữ liệu lịch sử | Quyết định số năm, hồ sơ được chuyển hoặc lưu tra cứu | Quy định lưu trữ, nhu cầu kiểm toán và báo cáo là gì? |
| Mapping và chuyển đổi | Bảng ánh xạ trường, quy tắc chuyển mã, script/ETL có phiên bản | Có cấu trúc 1–n, nhiều tiền tệ hoặc đơn vị tính khác nhau không? |
| Mock migration | Kết quả thử nạp, lỗi, thời gian chạy và kế hoạch khắc phục | Cần mấy lần chạy để đạt chất lượng và cửa sổ cutover? |
| Đối soát và sign-off | Biên bản số dòng, tổng số tiền, số dư, dòng lỗi và ngoại lệ | Ai ký xác nhận từng đối tượng dữ liệu và số dư? |
| Bảo mật dữ liệu | Masking cho UAT, quyền truy cập, lưu vết và xóa tệp tạm | Có dữ liệu cá nhân, tài chính hoặc bí mật kinh doanh không? |

Một kế hoạch dữ liệu nên phân trách nhiệm: **chủ dữ liệu nghiệp vụ** quyết định quy tắc đúng và phê duyệt làm sạch; **đội kỹ thuật** thực hiện trích xuất, chuyển đổi và nạp; **kế toán/tài chính** phê duyệt các số dư và khoản mục trọng yếu; **PM** theo dõi ngoại lệ trước cutover.

Ví dụ kiểm tra tồn kho tại thời điểm chốt: nguồn có 8.000 dòng SKU–kho, đích nạp đủ 8.000 dòng nhưng tổng giá trị lệch 450 triệu đồng vì sai phương pháp quy đổi đơn vị tính. Tỷ lệ nạp bản ghi 100% **không chứng minh chuyển dữ liệu thành công**. Cần đối soát số lượng, đơn giá/quy tắc tính, giá trị và các ngoại lệ theo kho, vật tư, đơn vị tiền tệ.

Ngân sách nên dự phòng vòng xử lý dữ liệu lỗi và **delta load** — chuyển các thay đổi phát sinh sau lần trích xuất chính. Nếu cửa sổ cutover ngắn, số lần chạy thử, năng lực xử lý và phương án rollback (khi khả thi) thường phải đầu tư thêm. Dữ liệu lịch sử không đưa vào ERP vẫn có thể cần hệ thống lưu trữ/tra cứu, bảo mật và chi phí duy trì riêng.

## 8. Ngân sách nguồn lực nội bộ và trách nhiệm

Giá nhà cung cấp chỉ chiếm một phần tổng công sức. Dự án cần người ra quyết định quy trình, người chuẩn hóa dữ liệu, người viết và chạy UAT, nhân viên hỗ trợ đào tạo, chuyên gia bảo mật và tài chính đối soát số dư. Nếu thiếu phân bổ thời gian thực tế, việc triển khai có thể trì hoãn dù đã mua đầy đủ dịch vụ.

### Tính tải công việc theo vai trò

```text
Ngày công nội bộ = Số người × Số ngày làm việc trong giai đoạn
                 × Tỷ lệ thời gian được phân bổ cho ERP

Chi phí quy đổi = Ngày công nội bộ × Chi phí bình quân trên ngày
```

Giả sử 4 nhân sự nghiệp vụ tham gia 40 ngày, mỗi người dành 50% thời gian: `4 × 40 × 50% = 80 ngày công`. Nếu chi phí quy đổi 1,1 triệu/ngày, giá trị nguồn lực là **88 triệu đồng**. Đây có thể là chi phí cơ hội của nhân lực hiện hữu; chỉ chuyển thành dòng tiền tăng thêm khi có thuê mới, tăng ca, thuê thay thế hoặc khoản chi thực tế khác.

| Vai trò | Trách nhiệm ngân sách/nguồn lực |
|---|---|
| Sponsor và ban chỉ đạo | Chốt ngân sách, ngưỡng dự phòng và quyết định thay đổi phạm vi lớn |
| PM triển khai | Lập WBS, tiến độ huy động, ngân sách theo gói, theo dõi dự báo đến hoàn thành |
| Chủ quy trình | Xác nhận yêu cầu, chịu trách nhiệm UAT, đào tạo và hiệu quả quy trình |
| Chủ dữ liệu | Ưu tiên làm sạch, phê duyệt mapping và biên bản đối soát |
| Kiến trúc/tích hợp/bảo mật | Xác nhận phạm vi giao diện, phân quyền, phi chức năng, hạ tầng và vận hành |
| Mua sắm/pháp chế | Xem điều khoản bản quyền, phạm vi hợp đồng, bảo hành, trách nhiệm và gia hạn |
| Tài chính | Xác nhận dòng tiền, thuế, tỷ giá, CAPEX/OPEX và giá trị chi phí nội bộ |

Trong lịch huy động, chỉ rõ người chủ chốt có thể dành bao nhiêu phần trăm thời gian cho ERP, những kỳ bận như khóa sổ tài chính và trách nhiệm xử lý công việc thường ngày. Không bố trí cùng một người “toàn thời gian” cho cả dự án ERP lẫn hoạt động vận hành chính khi không có phương án thay thế.

## 9. Quy trình ước tính ngân sách từ dưới lên

Một cách thực hành có thể kiểm soát và truy vết:

1. **Chốt ranh giới:** pháp nhân, kho, module, giai đoạn triển khai, số người dùng, kỳ TCO (ví dụ 36 hoặc 60 tháng), môi trường và SLA.
2. **Thiết lập WBS:** chia việc thành khảo sát, cấu hình, tùy chỉnh, tích hợp từng luồng, dữ liệu từng đối tượng, UAT, đào tạo, cutover và hypercare.
3. **Gắn đơn vị tính:** người dùng/tháng, môi trường/tháng, giao diện, đối tượng dữ liệu, ngày công, gói kiểm thử; ghi rõ số lượng, đơn giá và nguồn ước tính.
4. **Thu thập bằng chứng:** báo giá có phạm vi cụ thể, ước lượng ngày công từ chuyên gia, kết quả profiling dữ liệu, danh sách hệ thống và khối lượng giao dịch.
5. **Đánh dấu độ chắc chắn:** đã ký hợp đồng, đã nhận báo giá, ước lượng chuyên gia hoặc giả định sơ bộ; đặt owner và ngày cần xác nhận.
6. **Phân bổ theo tháng:** chỉ ra phí trả ngay lúc ký, phí trước go-live, phí từ go-live và phí gia hạn; đảm bảo dự toán tiền mặt không thiếu vào các cột mốc.
7. **Phân tích rủi ro và dự phòng:** tập trung vào tùy chỉnh, dữ liệu thiếu chất lượng, tích hợp với đối tác và phạm vi thay đổi; không dùng dự phòng như khoản được chi tự do.
8. **Phê duyệt và đóng phiên bản baseline:** tạo mã phiên bản ngân sách gắn với phạm vi và tiến độ. Khi có thay đổi, cập nhật dự báo có lưu vết, giữ lại ngân sách gốc để so sánh.

Mẫu một dòng ngân sách:

```text
ID: INT-CRM-ORDER-01
Hạng mục: Tích hợp đơn bán CRM → ERP
Đơn vị: giao diện
Số lượng: 1
Đơn giá dự kiến: 110 triệu đồng
Thành tiền: 110 triệu đồng
Một lần/định kỳ: Một lần
Thời điểm: Trước SIT
Bao gồm: Mapping, API, xử lý lỗi, SIT, tài liệu vận hành
Không bao gồm: Phí iPaaS theo tháng
Nguồn ước tính: Báo giá đã làm rõ phạm vi
Chủ sở hữu: Trưởng tích hợp
Giả định/rủi ro: API CRM sẵn có và được phía CRM mở môi trường thử
```

## 10. Ví dụ minh họa: TCO ERP trong ba năm

**Bối cảnh giả định:** Một doanh nghiệp phân phối triển khai ERP SaaS cho bán hàng, mua hàng, kho và kế toán, với 120 người dùng có phí. Dự án có 5 giao diện và một đợt chuyển dữ liệu. Các con số sau đây **chỉ dùng để luyện cách tính**, không phải bảng giá thị trường hoặc báo giá nhà cung cấp.

**Quy ước:** Đơn vị là **triệu đồng Việt Nam**, chưa gồm VAT; mọi dòng tiền và chi phí được ghi bằng VND; không tính chiết khấu, tăng giá hay tỷ giá biến động trong kịch bản gốc. Chi phí triển khai một lần phát sinh trước go-live. Phần định kỳ được đo trong **36 tháng kể từ go-live**. Bản quyền trong mô hình giả định bắt đầu tính từ go-live; trong hợp đồng thực tế phải kiểm tra ngày bắt đầu lập hóa đơn.

### A. Các khoản phát sinh một lần

| Hạng mục | Cơ sở ước tính | Chi phí (triệu đồng) |
|---|---|---:|
| Khảo sát hiện trạng, fit-gap, blueprint | Gói công việc | 260 |
| Cấu hình ERP lõi và phân quyền | Gói công việc | 760 |
| Xây dựng và kiểm thử tích hợp | 5 giao diện × 110 | 550 |
| Profiling, làm sạch, chuyển và đối soát dữ liệu | Gói công việc | 320 |
| UAT, đào tạo và quản trị thay đổi | Gói công việc | 240 |
| Cutover và hypercare giai đoạn đầu | Gói công việc | 180 |
| Đánh giá bảo mật ban đầu | Gói riêng, không trùng phần triển khai | 90 |
| **Tổng chi phí một lần trả cho bên ngoài** | | **2.400** |
| Nguồn lực nội bộ quy đổi | 1.000 ngày công × 1,1 triệu/ngày | 1.100 |

**Lưu ý:** 1.100 triệu đồng là **chi phí nguồn lực nội bộ để phân tích kinh tế**, giả định sử dụng người hiện hữu; chưa mặc nhiên là tiền phải chi thêm. Quỹ dự phòng được tính riêng bên dưới. Chi phí đánh giá bảo mật 90 triệu là của bên đánh giá độc lập, không trùng phí cấu hình phân quyền 760 triệu.

### B. Chi phí định kỳ kể từ go-live

| Hạng mục | Đơn giá (triệu đồng/tháng) | Số tháng | Thành tiền (triệu đồng) |
|---|---:|---:|---:|
| Thuê bao ERP: 120 người × 0,45 triệu/người/tháng | 54 | 36 | 1.944 |
| Module/add-on | 8 | 36 | 288 |
| Kết nối, backup và giám sát ngoài gói SaaS | 8 | 36 | 288 |
| Nền tảng tích hợp/iPaaS | 6 | 36 | 216 |
| Hỗ trợ vận hành thường xuyên theo SLA | 12 | 36 | 432 |
| Lưu trữ báo cáo và bản xuất dữ liệu bổ sung | 3 | 36 | 108 |
| **Tổng định kỳ** | **91** | **36** | **3.276** |

Phí hypercare ở bảng A là hỗ trợ chuyên sâu trong giai đoạn chuyển giao, còn phí hỗ trợ 12 triệu/tháng ở bảng B là dịch vụ vận hành thường xuyên có phạm vi khác; hợp đồng phải diễn đạt tách bạch để không tính tiền hai lần cho cùng ticket và cùng thời kỳ.

### C. Tổng hợp ngân sách

```text
Chi phí bên ngoài trước dự phòng = 2.400 + 3.276 = 5.676 triệu

Dự phòng rủi ro triển khai, giả định 15% × 2.400 = 360 triệu
(chỉ áp dụng lên chi phí bên ngoài phát sinh một lần)

Trần ngân sách bên ngoài có dự phòng = 5.676 + 360
                                    = 6.036 triệu

TCO kinh tế chưa dùng dự phòng = 5.676 + 1.100
                               = 6.776 triệu

Trần ngân sách kinh tế có dự phòng = 6.776 + 360
                                  = 7.136 triệu
```

**Diễn giải đúng:** 5.676 triệu là chi phí bên ngoài dự kiến theo giả định gốc; 360 triệu là **quỹ dự phòng chưa mặc nhiên sử dụng**; 6.036 triệu là trần ngân sách bên ngoài nếu phê duyệt toàn bộ dự phòng. Khoản 1.100 triệu nguồn lực nội bộ dùng để nhìn đủ nguồn lực dự án. Không được nhầm trần ngân sách 6.036 triệu với doanh thu hợp đồng hay với chi phí đã phát sinh thực tế.

Nếu chỉ nhìn phần chi bên ngoài theo kỳ, khoản định kỳ là `91 × 12 = 1.092 triệu đồng mỗi năm` trong ba năm sau go-live; cộng với 2.400 triệu chi phí ban đầu. Kế hoạch dòng tiền chi tiết vẫn phải trải theo **mốc hóa đơn và thanh toán thực tế**, vì nhà cung cấp có thể thu thuê bao theo năm hoặc thu một phần dịch vụ trước khi bàn giao.

### D. Kiểm tra độ nhạy của giả định

Từng kịch bản sau được tính **riêng** so với 5.676 triệu đồng chi phí bên ngoài dự kiến, chưa dùng dự phòng, chưa xét thuế:

| Thay đổi giả định | Chi phí tăng thêm (triệu đồng) | Chi phí bên ngoài mới (triệu đồng) |
|---|---:|---:|
| Tăng 20% người dùng ngay từ go-live: thêm 24 người trong 36 tháng | 24 × 0,45 × 36 = 388,8 | 6.064,8 |
| Thêm 1 giao diện cùng mức độ phức tạp với nhóm đang ước tính | 110 | 5.786 |
| Gói dữ liệu 320 triệu vượt dự toán 30% | 96 | 5.772 |
| Phí thuê bao ERP và add-on (62 triệu/tháng) tăng 5% mỗi năm từ năm 2, theo lãi kép | 113,46 | 5.789,46 |

Ở dòng tăng giá thuê bao: năm 1 trả `62 × 12 = 744 triệu`, năm 2 `744 × 1,05 = 781,2 triệu`, năm 3 `781,2 × 1,05 = 820,26 triệu`; chênh lệch so với mức cố định ba năm là `781,2 + 820,26 − 2 × 744 = 113,46 triệu`. Những kịch bản này không tự động cộng chồng; khi phân tích nhiều thay đổi đồng thời phải tính lại mô hình vì các biến có thể tương tác (ví dụ tăng cả số người dùng và đơn giá).

Một bảng dự toán tốt phải chỉ ra được *biến nào gây tăng tiền* thay vì chỉ hiển thị tổng. Bằng việc ghi đơn vị và công thức ở từng dòng, PM có thể trao đổi với nghiệp vụ: có cần đủ 120 người dùng toàn quyền ngay go-live, có thể cắt giảm giao diện ít cấp thiết, hay cần đầu tư sớm cho làm sạch dữ liệu để giảm rủi ro cutover?

## 11. Dự phòng, kiểm soát thay đổi và hợp đồng

**Dự phòng rủi ro** là ngân sách cho biến cố đã nhận diện nhưng chưa chắc xảy ra, chẳng hạn phát hiện dữ liệu trùng, API đối tác thay đổi hoặc tăng số vòng migration. **Dự phòng quản lý** dành cho bất định ngoài danh mục rủi ro đã ước tính có thể được doanh nghiệp quản lý ở cấp khác; phải có cơ chế phê duyệt riêng nếu được áp dụng. Không có tỷ lệ 10%, 15% hay 20% đúng cho mọi dự án: tỷ lệ phải dựa trên mức chưa chắc chắn của phạm vi, chất lượng khảo sát và khả năng xảy ra/tác động của từng rủi ro.

Đối với yêu cầu phát sinh (CR), ghi ít nhất: lý do, chức năng và quy trình ảnh hưởng, lựa chọn giữ chuẩn so với tùy chỉnh, ngày công tăng, bản quyền/hạ tầng kéo theo, tác động tới tích hợp và dữ liệu, tác động kiểm thử, tiến độ, vận hành sau go-live, nguồn ngân sách và người duyệt.

**Ví dụ:** yêu cầu thêm một pháp nhân mới có thể không chỉ cần thêm cấu hình tổ chức mà còn tăng số người dùng, bộ chứng từ, sơ đồ tài khoản, dữ liệu chuyển, luồng ngân hàng, kịch bản UAT và chi phí support. Nếu chỉ cộng chi phí cấu hình, ngân sách sẽ thiếu các phụ thuộc. CR phải được phê duyệt trước khi triển khai theo ngưỡng thẩm quyền đã xác định.

### Kế hoạch thanh toán gắn với bằng chứng

Nếu một hợp đồng dịch vụ triển khai có phạm vi và phí riêng, có thể thỏa thuận lịch nghiệm thu minh họa:

| Mốc | Tỷ trọng phí dịch vụ | Bằng chứng gợi ý |
|---|---:|---|
| Chốt blueprint/fit-gap | 15% | Phạm vi quy trình, gap, quyết định giải pháp và sign-off |
| Hoàn thành cấu hình lõi và kiểm thử nội bộ | 30% | Danh mục cấu hình, kịch bản đã thử, lỗi tồn được phân loại |
| Hoàn tất SIT và giao diện | 25% | Kịch bản tích hợp đầu-cuối, đối soát, xử lý lỗi |
| Hoàn tất UAT và diễn tập cutover | 20% | Biên bản UAT, dữ liệu đối soát, runbook và phê duyệt go-live |
| Bàn giao hypercare và vận hành | 10% | Tài liệu, hướng dẫn, SLA, tồn đọng chấp nhận được |

Các tỷ trọng trên là **ví dụ cách thiết kế**, không phải quy định ngành. Chúng chỉ áp dụng cho **phí dịch vụ của hợp đồng tương ứng**, không tự động áp dụng cho thuê bao hoặc mua hạ tầng. Kết nối thanh toán với kết quả kiểm chứng được giúp quản lý chất lượng bàn giao; các điều kiện bảo hành, khắc phục lỗi và quyền sử dụng tài liệu cần được nêu trong hợp đồng.

### Báo cáo quản trị chi phí theo tháng

| Chỉ số | Ý nghĩa và cách dùng |
|---|---|
| Budget baseline | Ngân sách đã phê duyệt tại thời điểm khóa phạm vi |
| Actual cost | Chi phí đã ghi nhận theo kỳ, có chứng từ hoặc quy tắc kế toán |
| Committed cost | Cam kết đã ký PO/hợp đồng nhưng chưa ghi nhận hết |
| Estimate to complete (ETC) | Dự toán phần việc còn lại, bao gồm thay đổi đã biết |
| Estimate at completion (EAC) | Chi phí dự báo hoàn thành, thường lập từ actual cộng ETC nhưng phải xử lý tránh đếm trùng cam kết |
| Variance at completion | EAC trừ ngân sách được phê duyệt; dấu dương là dự báo vượt |
| Remaining contingency | Phần dự phòng chưa giải ngân hoặc cam kết |

Khi báo cáo EAC, không cộng nguyên toàn bộ committed cost vào actual rồi cộng tiếp ETC nếu ETC đã bao gồm phần cam kết chưa thanh toán. Cần quản lý theo cùng mã WBS, phân tách **đã phát sinh**, **đã cam kết chưa phát sinh**, **chưa cam kết nhưng dự kiến cần**. Mỗi tháng rà riêng chi phí license, migration, tích hợp và thay đổi phạm vi vì các khoản này có cơ chế phát sinh khác nhau.

## 12. Những sai lầm phổ biến khi lập ngân sách ERP

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| So giá bản quyền giữa hai giải pháp nhưng phạm vi chức năng khác nhau | Chọn phương án có giá thấp giả tạo | Chuẩn hóa yêu cầu, module, số người dùng, điều kiện SLA và TCO cùng kỳ |
| Không tính môi trường non-production hoặc ngày bắt đầu thu thuê bao | Thiếu tiền trước go-live | Ghi số môi trường, phí kích hoạt và thời điểm lập hóa đơn |
| Gộp mọi kết nối thành một dòng “API” | Thiếu công xử lý lỗi và bảo trì | Lập hồ sơ riêng cho từng luồng và chiều dữ liệu |
| Cho rằng migration chỉ là import file | Thiếu thời gian làm sạch, đối soát, delta load | Phân bổ owner nghiệp vụ, nhiều vòng mock migration và cổng nghiệm thu |
| Không phân bổ người dùng nghiệp vụ làm UAT | UAT bị trì hoãn và nghiệm thu hình thức | Đặt lịch theo vai trò, ca làm việc và kỳ khóa sổ |
| Dùng quỹ dự phòng như tiền sẵn để thêm yêu cầu | Vượt trần khi rủi ro thật xảy ra | Quản lý dự phòng có hồ sơ rủi ro và quyết định giải ngân |
| Quên chi phí sau hypercare và phí tăng giá | TCO dự báo thấp | Tính 36–60 tháng, gia hạn, nâng cấp và giá trị tiêu thụ |
| Cộng trùng hạ tầng đã có trong SaaS với chi phí cloud tự ước tính | Phóng đại TCO và làm sai so sánh | Đối chiếu ma trận trách nhiệm và khoản bao gồm trong báo giá |

## 13. Bài tập thực hành

Một doanh nghiệp chuẩn bị triển khai ERP với các số liệu **giả định, đơn vị triệu đồng**:

- Dịch vụ triển khai lõi: 900 (một lần).
- Tích hợp: 4 giao diện, 100 mỗi giao diện (một lần).
- Làm sạch, chuyển và đối soát dữ liệu: 280 (một lần).
- Đào tạo, UAT và cutover: 220 (một lần).
- Thuê bao: 80 người dùng × 0,5 mỗi người/tháng.
- Dịch vụ hạ tầng và giám sát ngoài thuê bao: 10/tháng.
- Dịch vụ vận hành: 8/tháng.
- Phí định kỳ tính trong 36 tháng sau go-live; không có tăng giá, VAT hay chi phí nào khác trong bài tập.
- Dự phòng bằng 10% **tổng chi phí bên ngoài phát sinh một lần**; nguồn lực nội bộ dự án được quy đổi riêng là 500.

**Yêu cầu:**

1. Tính tổng chi phí bên ngoài phát sinh một lần.
2. Tính chi phí định kỳ hằng tháng và trong 36 tháng.
3. Tính TCO bên ngoài trước dự phòng và trần ngân sách bên ngoài có dự phòng.
4. Tính TCO kinh tế gồm nguồn lực nội bộ nhưng chưa sử dụng dự phòng.
5. Nếu cần thêm một giao diện 100 và 10 người dùng kể từ đầu năm thứ hai (còn 24 tháng), ước tính chi phí bên ngoài tăng thêm; giải thích vì sao phải lập CR.

<details>
<summary>Đáp án để tự đối chiếu</summary>

1. Một lần = `900 + 4 × 100 + 280 + 220 = 1.800 triệu`.
2. Định kỳ mỗi tháng = `80 × 0,5 + 10 + 8 = 58 triệu`; trong 36 tháng = `58 × 36 = 2.088 triệu`.
3. TCO bên ngoài trước dự phòng = `1.800 + 2.088 = 3.888 triệu`. Dự phòng = `10% × 1.800 = 180 triệu`. Trần ngân sách ngoài có dự phòng = `3.888 + 180 = 4.068 triệu`.
4. TCO kinh tế trước dự phòng = `3.888 + 500 = 4.388 triệu`. Khoản 500 là nguồn lực quy đổi, không tự coi là dòng tiền bổ sung.
5. Chi phí giao diện thêm là 100. Người dùng tăng thêm từ đầu năm thứ hai: `10 × 0,5 × 24 = 120 triệu`. Tổng tăng thêm là **220 triệu đồng**, chưa xét phí gateway/tải hạ tầng và nguồn lực nội bộ nếu phát sinh. Cần CR để xác nhận phạm vi, khả năng tích hợp, ảnh hưởng thử nghiệm, nguồn dự phòng và người phê duyệt; không tự trừ từ quỹ dự phòng mà không đánh giá rủi ro.

</details>

## 14. Hồ sơ bàn giao ngân sách tối thiểu

Trước khi trình phê duyệt đầu tư hoặc ký hợp đồng, nhóm ERP cần có:

1. **Danh mục phạm vi và giả định:** module, quy trình, pháp nhân, địa điểm, môi trường, số người dùng, lịch go-live và kỳ TCO.
2. **WBS và bảng dự toán có đơn giá:** gồm bản quyền, hạ tầng, triển khai, tích hợp từng luồng, dữ liệu từng nhóm, kiểm thử, đào tạo, cutover, vận hành và nhân lực nội bộ.
3. **Bảng đối chiếu báo giá:** phần bao gồm/không bao gồm, điều khoản tăng giá, ngày tính tiền, trách nhiệm nhà cung cấp và doanh nghiệp.
4. **Ma trận tích hợp và kế hoạch chuyển dữ liệu:** có dữ liệu đầu vào ước lượng công sức, kịch bản đối soát và số vòng chạy thử.
5. **Kế hoạch dòng tiền và nguồn lực:** phân theo tháng, cột mốc thanh toán, nguồn ngân sách, tỷ lệ tham gia của nhân sự chủ chốt.
6. **Danh mục rủi ro và quỹ dự phòng:** mỗi rủi ro có xác suất/tác động hoặc cơ sở ước tính, người quản lý và quy tắc giải ngân.
7. **Quy trình CR, nghiệm thu và dự báo:** lưu ngân sách gốc, phê duyệt thay đổi, đo actual/committed/ETC/EAC và bàn giao chi phí vận hành.

Khi ngân sách đủ chi tiết để truy từ **mục tiêu nghiệp vụ → hạng mục thực hiện → sản phẩm bàn giao → số lượng, đơn giá → thời điểm thanh toán**, các bên có thể phát hiện sớm thiếu phạm vi và quyết định đánh đổi trước khi chi phí trở thành phát sinh bắt buộc. Đó là nền tảng để triển khai ERP có kiểm soát, đối soát được chi phí và duy trì hệ thống bền vững sau chuyển đổi.
