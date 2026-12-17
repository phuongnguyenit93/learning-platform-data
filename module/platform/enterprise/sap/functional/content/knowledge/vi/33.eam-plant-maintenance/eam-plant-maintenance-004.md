# Đối chiếu thời điểm gọi bảo trì theo bộ đếm khi chỉ số được ghi bù sau ngày dự kiến

## 1. Mục tiêu và phạm vi

Trong SAP EAM/PM, một số đo có thể mô tả tình trạng thiết bị của hôm trước nhưng chỉ được ghi vào ERP sáng hôm sau. Khi đối chiếu một lần gọi bảo trì, phải trả lời riêng ba câu hỏi: thiết bị đã có chỉ số bao nhiêu tại lúc đo, hệ thống đã biết thông tin nào tại lúc kiểm tra, và lần lập lịch nào thực sự tạo đối tượng gọi bảo trì.

Bài thuộc phạm vi **SAP_FUNCTIONAL**, chương **Quản lý bảo trì SAP EAM/PM**. Trọng tâm là kiểm chứng dữ liệu chủ, chứng từ đo và lịch sử gọi bảo trì. Khi chuyển sang thực hiện, cần giữ liên kết từ thiết bị đến thông báo, lệnh PM và đối tượng nhận chi phí, nhưng không dùng bút toán chi phí để suy ra thời điểm thiết bị đến hạn.

Sau bài học, người học có thể:

- Phân biệt giờ đo, giờ ghi nhận hệ thống, giờ kiểm tra điều kiện và giờ thực hiện bảo trì.
- Giải thích vì sao hai lượt kiểm tra cùng một thiết bị cho kết quả khác nhau sau khi có số đo ghi bù.
- Tách ngưỡng bộ đếm thực tế khỏi ngày dự kiến và ngày gọi do kế hoạch SAP tính toán.
- Lập bộ bằng chứng cho một lần gọi đúng đối tượng, không làm mất dấu nhập muộn và không tạo lệnh trùng.

Các thao tác dưới đây là quy trình kiểm thử trên bản sao hoặc môi trường đào tạo. Tên ứng dụng, quyền xem nhật ký và hành vi lập lịch phải được xác nhận theo phiên bản SAP đang dùng; bài không giả định đã chạy trên một hệ thống thật.

## 2. Bốn mốc thời gian không được gộp làm một

| Mốc | Ý nghĩa | Câu hỏi đối chiếu |
|---|---|---|
| Thời điểm đo | Lúc người vận hành hoặc thiết bị đọc chỉ số ngoài thực tế | Số đo phản ánh tình trạng vào lúc nào? |
| Thời điểm ghi hệ thống | Lúc chứng từ đo được tạo hoặc dữ liệu được tiếp nhận thành công trong hệ thống cần kiểm tra | Từ lúc nào lượt xử lý mới có thể sử dụng chứng từ đó? |
| Thời điểm kiểm tra/lập lịch | Lúc chương trình hoặc người phụ trách đánh giá dữ liệu và điều kiện gọi | Lượt này nhìn thấy chứng từ nào, chạy với tham số nào? |
| Thời điểm thực hiện | Lúc công việc bảo trì được bố trí và thực hiện | Công việc có nằm trong khoảng dừng đã được duyệt không? |

SAP có dữ liệu phân biệt thời điểm đo với thời điểm tạo chứng từ. Ví dụ, tài liệu SAP S/4HANA 2021 FPS02 mô tả hai thuộc tính API `MeasurementReadingDateTime` và `MsmtDocumentCreationDateTime`, đều ở UTC. Tên trường hiển thị có thể khác trên giao diện hoặc phiên bản khác; cần kiểm tra ý nghĩa thay vì chỉ đọc nhãn “ngày”. [SAP: New Properties in Measurement Document API](https://help.sap.com/doc/413f072287e446d183fb78467747d272/2021/en-US/WN_OP2021_FPS02__EN.pdf#page=9)

Nếu dữ liệu đi qua cổng tích hợp, thời điểm gửi từ nguồn, thời điểm nhận thông điệp và thời điểm lưu thành công chứng từ ERP còn có thể khác nhau. Khi phân tích lượt xử lý ERP, bằng chứng cần chỉ ra thời điểm dữ liệu thực sự khả dụng tại ERP, không chỉ thời điểm nguồn đã gửi.

**Ghi bù đúng** là giữ thời điểm đo thực tế và giữ dấu vết hệ thống về việc nhập muộn. Không đổi giờ đo thành giờ nhập để làm dữ liệu có vẻ mới, cũng không sửa dấu vết tạo chứng từ về hôm trước để làm lịch sử có vẻ đúng hạn.

## 3. Ngưỡng thực tế khác với ngày gọi của kế hoạch

### 3.1 Các khái niệm cần đối chiếu

- **Bộ đếm (counter):** điểm đo theo dõi đại lượng tích lũy, chẳng hạn giờ vận hành.
- **Chứng từ đo (measurement document):** bản ghi kết quả đọc bộ đếm tại một thời điểm.
- **Mốc chỉ số đến hạn:** giá trị chỉ số cần kiểm tra cho lần bảo dưỡng đang xét.
- **Ngày dự kiến (planned date):** ngày được kế hoạch tính ra cho công việc.
- **Ngày gọi (call date):** mốc gọi dùng để chuẩn bị/tạo đối tượng thực hiện theo kế hoạch và các tham số lập lịch.
- **Đối tượng gọi (call object):** chứng từ được tạo từ lần gọi, chẳng hạn lệnh bảo trì hoặc thông báo, tùy loại kế hoạch.

Kế hoạch theo bộ đếm không chỉ là phép so sánh “chỉ số mới nhất ≥ ngưỡng”. SAP có thể dự phóng ngày dự kiến từ chỉ số và mức vận hành ước tính hằng năm; nếu chỉ số không được cập nhật, đối tượng gọi vẫn có thể được tạo theo dự phóng. Vì vậy, việc chưa thấy số đo vượt ngưỡng trong ERP không đủ để kết luận chưa từng có lần gọi. [SAP: Performance-Based Maintenance Plan](https://help.sap.com/docs/SAP_ERP_SPV/11825b10747e4ee4b91ecc1dba612536/bfa7ce5314894208e10000000a174cb4.html)

Khi lập lịch, SAP tạo hoặc cập nhật ngày dự kiến, ngày gọi và có thể sinh đối tượng gọi. Việc lưu số đo và việc lập lịch là các bước cần kiểm tra riêng. Không mặc định rằng mỗi lần lưu số đo lập tức tạo một lệnh PM. [SAP Learning: Exploring Proactive Maintenance](https://learning.sap.com/courses/applying-business-processes-in-enterprise-asset-management-with-intelligent-asset-management/exploring-proactive-maintenance_f7aa1497-fd7e-441f-aa6c-44427516896f)

### 3.2 Thông tin cần có trước khi giải thích một lần gọi

| Nhóm | Nội dung cần kiểm tra |
|---|---|
| Đối tượng kỹ thuật | Đúng equipment, functional location, điểm đo và đơn vị |
| Bộ đếm | Giá trị tích lũy hay chênh lệch; có thay bộ đếm, quay vòng hoặc hủy chứng từ không |
| Kế hoạch | Kế hoạch và maintenance item thực sự gắn với bộ đếm nào |
| Cơ sở tính hạn | Mốc bắt đầu, chỉ số nền, chu kỳ/gói bảo trì và mốc đến hạn của lần đang xét |
| Dự phóng | Mức vận hành ước tính hằng năm và chỉ số được dùng để tính |
| Điều khiển gọi | Call horizon, trạng thái lần gọi, điều kiện hoàn tất lần trước và các tham số liên quan |
| Thực thi | Nhật ký lập lịch, phạm vi chọn, thời điểm chạy, lỗi và đối tượng đã sinh |

Không được tự suy ra chu kỳ tiếp theo chỉ từ một mốc “2.000 giờ”. Cần biết đó là mốc tích lũy nào, chu kỳ bao nhiêu và cơ sở tính sau hoàn tất. Tương tự, thiếu mức vận hành ước tính và tham số gọi thì không tính được chính xác ngày gọi SAP từ số liệu bài tập.

## 4. Đề thực hành NM-06: số đo ghi bù của EQ-01

### 4.1 Dữ kiện

Tất cả thời gian dưới đây thuộc tháng 06/2026, giờ Việt Nam, UTC+7. Dấu chấm trong `1.995`, `2.000`, `2.001` phân tách hàng nghìn, không phải phần thập phân.

| Dữ kiện | Giá trị |
|---|---|
| Nhà máy | NM01 |
| Thiết bị | EQ-01 |
| Vị trí chức năng | FL-01 |
| Mốc bảo dưỡng cần xét | 2.000 giờ tích lũy |
| Chỉ số trước đó | 1.995 giờ; đề không cung cấp giờ đo của bản ghi này |
| Lần đo mới | 2.001 giờ lúc 16:00 ngày 21/06/2026 |
| Lúc nhập bù vào ERP | 08:00 ngày 22/06/2026 |
| Lượt kiểm tra thứ nhất | Cuối ngày 21/06, chỉ thấy 1.995 giờ |
| Lượt kiểm tra thứ hai | 08:15 ngày 22/06, thấy 2.001 giờ và nhận biết đã đến hạn |
| Khoảng dừng được duyệt | 12:00–13:00 ngày 22/06 |
| Hồ sơ thực hiện | Thông báo BT-22 và lệnh PM-22 |

Trong dữ liệu lập lịch liên quan, MX-01 có ca 08:00–17:00, không chạy song song. Lệnh A đã cố định 08:00–12:00; sau khoảng dừng là đổi sản phẩm 13:00–14:00 và lệnh B 14:00–17:00. Không được chèn công việc gấp vào khoảng 08:00–12:00 của A. Khoảng 12:00–13:00 đã được duyệt cho việc bảo trì của tình huống.

Phần kiểm tra điều kiện của bài dùng mốc tích lũy 2.000 giờ và hai ảnh chụp dữ liệu như đã cho. Đề chưa cung cấp mức vận hành ước tính, call horizon, giờ chạy lập lịch tạo chứng từ hoặc ngày dự kiến SAP đã lưu. Không tự bổ sung chúng để khẳng định một ngày gọi tự động chính xác.

### 4.2 Yêu cầu dành cho người học

1. Lập dòng thời gian, phân biệt thời điểm đo, thời điểm nhập và hai lượt kiểm tra.
2. Xác định mỗi lượt có thể kết luận điều gì từ dữ liệu nó nhìn thấy.
3. Tính mức tăng chỉ số, phần còn thiếu trước mốc bảo dưỡng và phần vượt mốc của lần đo mới.
4. Tính độ trễ nhập liệu và khoảng thời gian từ lúc nhập đến lượt kiểm tra tiếp theo. Giải thích vì sao các khoảng này không phải số giờ vận hành máy.
5. Nêu bằng chứng còn thiếu để xác nhận thời điểm SAP thực sự tạo đối tượng gọi.
6. Đề xuất cách nối hồ sơ đến BT-22, PM-22 và bố trí công việc trong khoảng dừng đã duyệt mà không tạo trùng.

Hãy hoàn thành bảng dưới trước khi đọc phần tự đối chiếu:

| Mốc quan sát | Chỉ số đã khả dụng trong ERP | Nhận định theo số đo | Bằng chứng cần lưu |
|---|---|---|---|
| Cuối 21/06 | … | … | … |
| 08:00 ngày 22/06 | … | … | … |
| 08:15 ngày 22/06 | … | … | … |
| 12:00–13:00 ngày 22/06 | … | … | … |

## 5. Quy trình đối chiếu trên môi trường kiểm thử

### Bước 1. Xác nhận đúng thiết bị và bộ đếm

Mở EQ-01, kiểm tra quan hệ với FL-01 và điểm đo dùng cho giờ vận hành. Đối chiếu đơn vị giờ, trạng thái sử dụng, cơ sở chỉ số và maintenance item đang quản lý lần bảo dưỡng 2.000 giờ.

Xác nhận số `2.001` là **chỉ số tích lũy 2.001 giờ**, không phải lượng tăng thêm 2.001 giờ. Trong nhánh không thay bộ đếm hoặc quay vòng này, chênh lệch giữa hai chỉ số là phép trừ trực tiếp. Nếu hệ thống thử phát hiện thay bộ đếm hoặc quay vòng, phải xử lý theo dữ liệu thực tế và tách nhánh kiểm thử, không áp dụng máy móc phép trừ của bài.

Lưu mã kế hoạch, item, điểm đo và số chứng từ thực tế do hệ thống sinh. BT-22 và PM-22 là định danh tình huống; nếu môi trường tự cấp số khác, lập bảng ánh xạ, không giả định có thể nhập tùy ý mã lệnh này.

### Bước 2. Giữ bằng chứng của lượt cuối ngày 21/06

Lưu kết quả kiểm tra cho thấy lượt này chỉ nhìn thấy chỉ số 1.995. Ghi kèm thời điểm chạy, múi giờ, phạm vi chọn và trạng thái xử lý.

Nếu đang mô phỏng lại sau khi đã có dữ liệu nhập bù, không thể dùng một báo cáo hiện tại lọc “ngày đo đến 21/06” để chứng minh những gì lượt cũ đã biết. Báo cáo đó có thể hiển thị số đo 2.001 vì ngày đo của nó là 21/06, dù chứng từ chỉ được tạo ngày 22/06. Cần ảnh chụp đã lưu, nhật ký chạy hoặc dữ liệu có dấu vết thời điểm khả dụng để tái dựng lịch sử.

Trong bản sao đào tạo, có thể kiểm thử tuần tự trạng thái trước và sau khi có chứng từ mới, đồng thời ghi rõ đây là mô phỏng hai trạng thái. Không đổi đồng hồ máy chủ hoặc sửa dấu vết tạo chứng từ để giả lập lịch sử.

### Bước 3. Kiểm tra chứng từ nhập bù

Chứng từ phải phản ánh các dữ kiện sau:

| Thuộc tính nghiệp vụ | Giá trị cần đối chiếu |
|---|---|
| Thiết bị/điểm đo | Đúng bộ đếm của EQ-01 |
| Chỉ số | 2.001 giờ tích lũy |
| Thời điểm đo | 16:00 ngày 21/06/2026, UTC+7 |
| Thời điểm ghi hệ thống | 08:00 ngày 22/06/2026, UTC+7 theo tình huống |
| Nguồn chứng minh | Phiếu đo hoặc nhật ký nguồn, người ghi và lý do ghi bù nếu có |
| Trạng thái | Được lưu thành công và hợp lệ để dùng trong phép kiểm tra |

Nếu xem dấu thời gian UTC, 16:00 ngày 21/06 tại Việt Nam tương ứng 09:00 UTC ngày 21/06; 08:00 ngày 22/06 tương ứng 01:00 UTC ngày 22/06. Không trộn một cột UTC với một cột giờ Việt Nam rồi kết luận sai độ trễ.

Không tạo thêm một chứng từ để “làm mới” cùng số đo nếu chứng từ gốc đã ghi đúng. Khi có lỗi nhập, dùng cách sửa/hủy được phiên bản và quyền hạn hỗ trợ, giữ liên kết chứng từ và kiểm tra lại ảnh hưởng; không che lỗi bằng một số đo giả.

### Bước 4. Đối chiếu lượt 08:15 ngày 22/06

Kiểm tra chứng từ 2.001 giờ đã khả dụng và được phép sử dụng trước khi lượt này chạy. Ghi lại kết quả nhận biết đến hạn, tham chiếu chứng từ đo và thời điểm kiểm tra.

Sau đó kiểm tra **riêng lịch sử kế hoạch và lần gọi**:

1. Có lần gọi nào cho cùng kỳ bảo dưỡng đã tồn tại trước khi nhập bù không?
2. Ngày dự kiến và ngày gọi đang lưu là gì? Chúng được tính với bộ tham số nào?
3. Lượt lập lịch nào đã xử lý kế hoạch? Lượt đó hoàn tất hay có lỗi?
4. Đối tượng gọi đã được tạo chưa, mã nào, liên kết với item nào và thời điểm tạo nào?
5. Có điều kiện hoàn tất lần trước hoặc trạng thái kế hoạch đang ngăn xử lý không?

Trước khi lập lịch lại kế hoạch theo bộ đếm, cần kiểm tra tính cập nhật của chỉ số. Việc tính lịch còn phụ thuộc chu kỳ/gói bảo trì, tham số lập lịch và mức vận hành ước tính. [SAP: Rescheduling](https://help.sap.com/docs/SAP_ERP_SPV/11825b10747e4ee4b91ecc1dba612536/a1a47550df6bbb10e10000000a423f68.html)

Không khởi tạo lại kế hoạch, thay chỉ số nền, đánh dấu hoàn tất giả hoặc hủy lịch chỉ để ép xuất hiện một lệnh ngày 22/06. Chọn chức năng xử lý được môi trường thử hỗ trợ, lưu kết quả trước/sau và giải thích mọi thay đổi ngày dự kiến bằng dữ liệu, không chỉ bằng việc “đã chạy lại”.

### Bước 5. Nối sang hồ sơ thực hiện mà không gọi trùng

Đối chiếu BT-22 và PM-22 với EQ-01, FL-01, lần bảo dưỡng và kết quả kiểm tra. Không giả định mọi loại kế hoạch luôn sinh thông báo rồi mới sinh lệnh. Nếu kế hoạch đã tạo một lệnh cho cùng nhu cầu, phải kiểm tra để dùng hoặc liên kết đúng hồ sơ thay vì tạo thêm PM-22 độc lập.

Điều kiện `chỉ số ≥ 2.000` vẫn đúng sau lần kiểm tra đầu tiên. Một lượt chạy lại không đại diện cho một nhu cầu bảo dưỡng mới. Khóa kiểm soát nghiệp vụ nên nhận diện cùng kế hoạch, item và kỳ/lần gọi; chứng từ đo là bằng chứng hỗ trợ, không phải lý do để mỗi lần đọc lại tạo thêm một lệnh.

Việc nhập số đo, việc phát hiện đến hạn và việc tạo BT-22/PM-22 không chứng minh công việc đã hoàn thành. Chỉ xác nhận thực hiện khi có chứng cứ thực hiện phù hợp. Không tự đặt lại bộ đếm về 0 sau bảo dưỡng nếu thiết bị và quy trình không yêu cầu.

### Bước 6. Kiểm tra khoảng dừng sản xuất

Bố trí công việc vào 12:00–13:00 ngày 22/06 đã được duyệt. Việc phát hiện lúc 08:15 không cho phép chèn bảo trì vào A đang cố định 08:00–12:00.

Nhánh PM của NM-06 có tổng công nội bộ 1,5 giờ, gồm 30 phút chuẩn bị ngoài khoảng dừng máy. Vì vậy, tổng giờ công không tự động bằng thời gian máy ngừng: cần tách phần chuẩn bị khỏi phần cần dừng máy. Nếu thực tế phát sinh công việc không thể hoàn tất trong khoảng được duyệt, phải đánh giá lại công suất và phê duyệt thay đổi, không âm thầm kéo dài sang đổi sản phẩm hoặc lệnh B.

Chi phí PM-22 được theo dõi riêng theo đối tượng nhận đã duyệt là CC-01. Không cộng chi phí bảo trì vào MO-06 đã chốt giá thành. Việc đối chiếu chi phí không làm thay đổi các dấu thời gian của chứng từ đo và lần kiểm tra.

## 6. Tự đối chiếu kết quả NM-06

### 6.1 Các phép tính đúng

```text
Mức tăng giữa hai chỉ số = 2.001 − 1.995 = 6 giờ vận hành
Còn thiếu tại chỉ số cũ = 2.000 − 1.995 = 5 giờ vận hành
Vượt mốc tại lần đo mới = 2.001 − 2.000 = 1 giờ vận hành

Độ trễ ghi nhận = 08:00 ngày 22/06 − 16:00 ngày 21/06 = 16 giờ lịch
Từ nhập đến lượt kiểm tra sau = 08:15 − 08:00 = 15 phút
Từ đo đến lượt phát hiện đã cho = 16 giờ 15 phút
```

Sáu giờ tăng bộ đếm không phải sáu giờ kể từ lần nhập trước. Đề không cho thời điểm đo của chỉ số 1.995 nên không tính được tốc độ vận hành trung bình giữa hai lần đo. Khoảng 16 giờ trễ nhập và 16 giờ 15 phút đến lượt phát hiện là thời gian lịch, không phải số giờ thiết bị thực sự chạy hoặc số giờ vượt hạn vận hành.

### 6.2 Diễn giải dòng thời gian

| Mốc | Kết luận được phép rút ra | Điều không được suy ra |
|---|---|---|
| Bản ghi trước là 1.995 | Chỉ số này thấp hơn mốc 2.000 đúng 5 giờ | Không biết chính xác lúc thiết bị sẽ đạt mốc nếu thiếu mức vận hành |
| 16:00 ngày 21/06 đo 2.001 | Thiết bị đã đạt hoặc vượt mốc vào thời điểm đo; lần đo này vượt 1 giờ | Không biết chính xác giờ/phút nó đi qua 2.000 |
| Lượt cuối 21/06 chỉ thấy 1.995 | Dữ liệu số đo mà lượt này nhìn thấy chưa chứng minh đã đạt ngưỡng | Không thể kết luận ngoài thực tế chưa đến hạn hoặc SAP chưa có lần gọi dự phóng |
| 08:00 ngày 22/06 nhập bù | ERP có thêm chứng từ cho phép đánh giá tình trạng đã đo ngày trước | Không được coi đây là thời điểm thiết bị mới vượt mốc |
| 08:15 ngày 22/06 kiểm tra | Theo tình huống, lượt này nhận biết đã đến hạn từ số đo 2.001 | Chưa đủ chứng cứ khẳng định lệnh PM đã được tạo đúng 08:15 |
| 12:00–13:00 ngày 22/06 | Đây là khoảng dừng được duyệt để bố trí việc bảo trì | Không chứng minh công việc đã thực hiện hoặc hoàn tất nếu thiếu xác nhận |

Với giả định bộ đếm tăng bình thường và hai số đo hợp lệ, thời điểm đạt 2.000 nằm sau lần đo 1.995 và không muộn hơn 16:00 ngày 21/06. Đề không cho đủ dữ liệu để xác định chính xác hơn. Không nội suy tùy ý một giờ vượt mốc.

### 6.3 Kết luận mẫu cho biên bản

> EQ-01 tại FL-01 có số đo 2.001 giờ lúc 16:00 ngày 21/06/2026, vượt mốc bảo dưỡng 2.000 giờ đúng 1 giờ vận hành. Chứng từ được nhập bù lúc 08:00 ngày 22/06. Lượt cuối ngày 21/06 chỉ thấy 1.995 giờ; lượt 08:15 ngày 22/06 nhận biết đã đến hạn. Độ trễ ghi nhận là 16 giờ lịch. Chưa đủ dữ kiện để xác định chính xác thời điểm vượt mốc hoặc ngày gọi tự động SAP. Cần đối chiếu lịch sử kế hoạch và đối tượng gọi để xác nhận thời điểm tạo chứng từ. Công việc được bố trí trong khoảng dừng 12:00–13:00 đã được duyệt, với hồ sơ BT-22/PM-22 và kiểm soát không tạo trùng.

## 7. Ma trận kiểm thử và bằng chứng nghiệm thu

Các ca sau kiểm tra cùng một nhánh EQ-01. Khi cần quay về trạng thái trước nhập bù, dùng bản sao hoặc dữ liệu kiểm thử được chuẩn bị sẵn, không sửa lịch sử môi trường thật.

| Ca | Cách kiểm tra | Kết quả mong đợi | Bằng chứng |
|---|---|---|---|
| T1: Trước nhập bù | Kiểm tra trạng thái dữ liệu mà lượt cuối 21/06 được phép thấy | Chỉ số quan sát là 1.995; không gán cho lượt cũ kiến thức từ chứng từ tạo ngày sau | Ảnh chụp/nhật ký lượt cũ hoặc hồ sơ mô phỏng |
| T2: Nhập bù đúng thời điểm | Đối chiếu ngày giờ đo và dấu vết tạo | Đo 16:00 ngày 21/06, nhập 08:00 ngày 22/06; không bị gộp thành một mốc | Chứng từ đo, nhật ký nguồn/ghi nhận |
| T3: Đánh giá sau nhập | Kiểm tra lượt 08:15 ngày 22/06 | Thấy 2.001 và nhận biết đã đến hạn | Kết quả lượt kiểm tra và tham chiếu số đo |
| T4: Lệnh thực tế | Tra lịch sử lần gọi và hồ sơ thực hiện | Có thể truy ra mã và thời điểm tạo thật; không suy từ giờ kiểm tra | Kế hoạch, item, lần gọi, BT-22/PM-22 hoặc bảng ánh xạ |
| T5: Chạy kiểm tra lại | Đánh giá lại cùng nhu cầu với cùng dữ liệu hợp lệ | Không phát sinh nhu cầu/lệnh thứ hai cho cùng kỳ chỉ vì điều kiện vẫn đúng | Danh sách đối tượng gọi trước/sau, nhật ký xử lý |
| T6: So sánh báo cáo hồi cứu | Sau nhập bù, xem dữ liệu theo ngày đo 21/06 và so với bằng chứng T1 | Giải thích được vì sao báo cáo hiện tại có 2.001 nhưng lượt cũ chỉ thấy 1.995 | Hai góc nhìn dữ liệu và dấu thời gian khả dụng |
| T7: Kiểm tra lịch dừng | Đối chiếu PM với lịch A, đổi sản phẩm và B | Giữ khoảng 12:00–13:00; không chiếm 08:00–12:00 của A | Lịch được duyệt và phân bổ công việc |

Một ca chỉ được ghi “đạt” khi có bằng chứng tương ứng. Nếu hệ thống chưa sinh đối tượng gọi, ghi rõ “đã phát hiện đến hạn, chưa có đối tượng gọi” và nguyên nhân đang kiểm tra; không dùng trạng thái đạt ngưỡng thay cho xác nhận tạo lệnh.

### Hồ sơ tối thiểu cần bàn giao

- Mã thiết bị, vị trí chức năng, điểm đo, đơn vị và mốc đến hạn.
- Số chứng từ đo trước/sau, giá trị, thời điểm đo, thời điểm khả dụng trong ERP và múi giờ.
- Bằng chứng hai lượt kiểm tra, dữ liệu đầu vào và kết quả mỗi lượt.
- Kế hoạch/item, tham số ảnh hưởng đến lịch, lịch sử lần gọi và đối tượng đã sinh hoặc lý do chưa sinh.
- Liên kết BT-22/PM-22 hoặc bảng ánh xạ số thực tế, cùng khoảng dừng đã duyệt.
- Kết quả kiểm tra không trùng và các ngoại lệ chưa xử lý.

## 8. Sai lệch thường gặp và cách khoanh vùng

| Hiện tượng | Khả năng cần kiểm tra | Hướng xử lý |
|---|---|---|
| Báo cáo hôm nay nói chỉ số 21/06 là 2.001, trái với nhật ký lượt cũ | Báo cáo nhìn theo ngày đo, không phản ánh dữ liệu đã khả dụng tại lần chạy cũ | Đối chiếu thêm dấu vết tạo/tiếp nhận và nhật ký lượt cũ |
| Giải thích thiết bị chỉ đến hạn vào 22/06 | Nhầm giờ ghi hệ thống với giờ đo hoặc giờ vượt ngưỡng | Giữ ngày đo 21/06; ghi riêng giờ phát hiện 22/06 |
| Hệ thống có lần gọi trước khi thấy số đo 2.001 | Kế hoạch dự phóng hoặc call horizon tạo gọi sớm | Kiểm tra bộ tham số và lịch sử gọi; không vội kết luận gọi sai |
| 08:15 đã đạt ngưỡng nhưng chưa thấy lệnh | Chưa chạy lập lịch, phạm vi chọn sai, trạng thái ngăn xử lý hoặc lượt chạy lỗi | Tra nhật ký và cấu hình thực tế trước khi chạy lại |
| Tổng chỉ số tăng quá lớn | Nhập 2.001 như lượng tăng thay vì chỉ số tích lũy | Đối chiếu cách nhập, giá trị tích lũy và chênh lệch với bản ghi trước |
| Hai lệnh cho một lần bảo dưỡng | Tạo thủ công sau khi kế hoạch đã tạo hoặc thiếu kiểm tra trùng | Đối chiếu cùng kế hoạch/item/kỳ gọi, xử lý trùng theo quy trình phê duyệt |
| Khoảng trễ bị lệch 7 giờ | Trộn UTC với giờ Việt Nam | Quy đổi cùng múi giờ trước khi tính |
| Công 1,5 giờ bị coi là dừng máy 1,5 giờ | Không tách 30 phút chuẩn bị ngoài khoảng dừng | Tách công chuẩn bị và phần thực hiện cần dừng máy |

**Nguyên tắc chốt bài:** không sửa quá khứ để làm lịch sử có vẻ đúng. Hãy chứng minh đúng dữ liệu đã có ở từng lượt, đúng cách kế hoạch tạo lần gọi và đúng khoảng thời gian được phép thực hiện bảo trì.
