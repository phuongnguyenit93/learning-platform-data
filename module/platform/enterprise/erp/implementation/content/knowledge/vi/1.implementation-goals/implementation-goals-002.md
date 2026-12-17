# Xác định vấn đề kinh doanh và kết quả cần đạt sau triển khai ERP

## 1. Vì sao phải xác định vấn đề trước khi chọn ERP?

Triển khai ERP (Enterprise Resource Planning) là một chương trình thay đổi cách doanh nghiệp vận hành, sử dụng dữ liệu và phối hợp giữa các phòng ban. Cài đặt thành công phần mềm chỉ là **đầu ra của dự án**; điều doanh nghiệp cần là **kết quả kinh doanh có thể kiểm chứng** sau khi hệ thống đi vào hoạt động.

Trong phạm vi triển khai ERP, các công việc như lựa chọn giải pháp, khảo sát chênh lệch (fit–gap), cấu hình quy trình, tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành đều phải phục vụ những mục tiêu đã được thống nhất từ đầu. Nếu không có mục tiêu kinh doanh rõ ràng, nhóm dự án rất dễ đánh giá thành công bằng số màn hình đã cấu hình, số người đã được đào tạo hoặc ngày go-live, trong khi vấn đề ban đầu vẫn tồn tại.

Cần phân biệt năm khái niệm:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ tại doanh nghiệp phân phối |
|---|---|---|
| **Hiện tượng** | Điều gì đang xảy ra? | Nhân viên bán hàng nhiều lần xác nhận đơn khi kho thực tế không còn hàng. |
| **Vấn đề kinh doanh** | Hiện tượng đó gây tổn thất hoặc rủi ro gì? | Đơn phải sửa, giao hàng trễ, khách khiếu nại và phát sinh chi phí xử lý lại. |
| **Nguyên nhân gốc (cần xác minh)** | Vì sao hiện tượng xuất hiện? | Xuất kho cập nhật chậm, mã hàng không thống nhất, quy tắc giữ hàng chưa rõ. |
| **Kết quả mong muốn** | Điều gì phải cải thiện và cải thiện bao nhiêu? | Giảm tỷ lệ đơn phải sửa vì chênh lệch tồn kho từ 12% xuống tối đa 3%. |
| **Năng lực/giải pháp dự kiến** | Cần thay đổi gì để đạt kết quả? | Đồng bộ giao dịch kho–bán hàng, chuẩn hóa mã hàng, thiết lập kiểm soát đặt hàng. |

Phát biểu “doanh nghiệp cần mua ERP mới” là một đề xuất giải pháp, chưa phải vấn đề kinh doanh. Phát biểu “bộ phận bán hàng mất trung bình hai giờ mỗi ngày để đối chiếu tồn kho giữa ba nguồn dữ liệu, khiến 12% đơn cần sửa” xác định rõ tình trạng và tác động để khảo sát.

## 2. Tìm đúng vấn đề bằng quy trình và bằng chứng

### 2.1. Xuất phát từ luồng công việc xuyên phòng ban

ERP liên kết các chức năng nên vấn đề hiếm khi nằm trọn trong một phòng ban. Nhóm triển khai cần quan sát giao dịch từ lúc bắt đầu đến lúc kết thúc:

- **Bán hàng đến thu tiền (order-to-cash):** nhận đơn, kiểm tra tồn, xác nhận giao, xuất kho, lập hóa đơn, ghi nhận công nợ, thu tiền.
- **Mua hàng đến thanh toán (procure-to-pay):** đề nghị mua, phê duyệt, đặt hàng, nhận hàng, đối chiếu hóa đơn, thanh toán.
- **Kho và kế toán:** nhập–xuất–chuyển kho, kiểm kê, định giá tồn kho, đối chiếu sổ phụ và sổ cái, khóa kỳ.
- **Dữ liệu và kiểm soát:** tạo mã đối tác/hàng hóa, phân quyền, phê duyệt ngoại lệ, lưu dấu vết thay đổi.

Với mỗi luồng, ghi nhận điểm khởi đầu và kết thúc, bộ phận bàn giao, hệ thống đang dùng, tệp Excel hay thao tác thủ công, điểm nhập dữ liệu lặp lại và trường hợp ngoại lệ. Hãy hỏi “giao dịch thực tế đi qua đâu?” thay vì chỉ hỏi “phòng ban muốn tính năng gì?”.

### 2.2. Thu thập bằng chứng từ nhiều nguồn

Nên kết hợp phỏng vấn người thực hiện, quan sát giao dịch, trích xuất dữ liệu và kiểm tra hồ sơ đối soát. Một vấn đề được xem là đủ rõ khi có thể mô tả **ai bị ảnh hưởng, xảy ra khi nào, tần suất bao nhiêu, tổn thất/rủi ro gì và bằng chứng lấy từ đâu**.

| Nguồn thông tin | Điều cần xác minh | Lưu ý |
|---|---|---|
| Phỏng vấn bán hàng, kho, kế toán, mua hàng | Thao tác chậm, nhập lại, chờ duyệt, bàn giao thiếu thông tin | Lấy ví dụ một giao dịch cụ thể; tránh coi cảm nhận là số liệu. |
| Nhật ký hệ thống và dấu thời gian | Số giao dịch, thời gian xử lý, số lần sửa hoặc trả lại | Kiểm tra hệ thống có ghi đủ thao tác ngoài hệ thống hay không. |
| Báo cáo vận hành, khiếu nại, đối soát | Sai lệch số lượng/giá trị, đơn trễ, chênh công nợ | Chuẩn hóa cách tính giữa các bộ phận. |
| Kiểm tra mẫu giao dịch ngoại lệ | Lỗi phát sinh tại bước nào, ai phát hiện, cách khắc phục | Mẫu cần gồm cả giao dịch bình thường và giao dịch lỗi. |
| Quy định và ma trận phân quyền hiện hành | Quy tắc phê duyệt, trách nhiệm và điểm kiểm soát | Phân biệt lỗi do thiết kế quy trình với lỗi do ứng dụng. |

**Ví dụ phân tích nguyên nhân:** Sales cho rằng phần mềm cũ hiển thị tồn kho sai. Quan sát phát hiện có phiếu xuất đã thực hiện tại kho nhưng chưa được nhập vào hệ thống; đồng thời một số mã hàng được tạo hai lần. Nâng cấp phần mềm mà không sửa thời điểm ghi nhận giao dịch và dữ liệu danh mục có thể không giải quyết được vấn đề. Trong khảo sát fit–gap, các nguyên nhân giả thuyết này phải được kiểm chứng, không vội mặc định mọi chênh lệch đều là thiếu tính năng ERP.

### 2.3. Thiết lập đường cơ sở (baseline)

Baseline là mức hoạt động **trước khi thay đổi**, dùng làm mốc đối chiếu sau triển khai. Một baseline tốt có kỳ đo và phạm vi rõ ràng, định nghĩa chỉ tiêu nhất quán, nguồn dữ liệu có thể truy vết và người nghiệp vụ xác nhận.

Quy trình thực hiện:

1. Chọn khoảng thời gian đại diện, ví dụ ba tháng gần nhất; ghi chú mùa cao điểm, thay đổi chính sách hoặc biến động bất thường.
2. Thống nhất phạm vi: chi nhánh, kho, nhóm sản phẩm, loại đơn hàng, đơn vị tiền tệ và các giao dịch loại trừ.
3. Xác định mẫu số cho chỉ tiêu tỷ lệ; lưu cả số giao dịch lỗi lẫn tổng số giao dịch hợp lệ.
4. Kiểm tra chất lượng dữ liệu, đối chiếu mẫu giữa hệ thống, Excel và chứng từ gốc; ghi rõ tỷ lệ dữ liệu thiếu hoặc khó xác minh.
5. Lưu kỳ đo, nguồn, công thức và bản xác nhận của chủ quy trình. Nếu chưa có dữ liệu tin cậy, ghi “chưa xác lập baseline” và giao việc đo bổ sung; không tự tạo số liệu.

Với thời gian xử lý, chỉ dùng số trung bình đôi khi che mất những trường hợp quá chậm. Có thể bổ sung trung vị và **P90** (90% giao dịch có thời gian xử lý không vượt mức này) nếu dữ liệu đáp ứng. Để so sánh trước–sau, phải dùng cùng điểm bắt đầu/kết thúc, cách tính ngày làm việc và quy tắc xử lý ngoại lệ.

## 3. Chuyển vấn đề thành kết quả cần đạt

Một cách thiết kế mục tiêu hữu ích là lập chuỗi liên kết:

**Vấn đề kinh doanh → nguyên nhân đã/đang kiểm chứng → kết quả kinh doanh → chỉ số đo → năng lực cần có → hạng mục triển khai → bằng chứng nghiệm thu.**

Ví dụ:

| Tầng mục tiêu | Nội dung minh họa |
|---|---|
| Vấn đề | Đơn hàng bị sửa sau xác nhận do tồn kho bán được không chính xác. |
| Kết quả kinh doanh | Ít đơn phải sửa, giảm công xử lý lại và giảm trì hoãn giao hàng. |
| Chỉ số | Tỷ lệ đơn phải sửa vì sai tồn kho ≤ 3% sau 90 ngày vận hành ổn định. |
| Năng lực cần có | Mã hàng thống nhất; cập nhật tồn kịp thời; quy tắc giữ hàng và cảnh báo khi xác nhận. |
| Hạng mục triển khai | Chuẩn hóa dữ liệu chủ, cấu hình luồng kho–bán hàng, tích hợp nếu có hệ thống ngoài ERP, kiểm soát quyền điều chỉnh. |
| Minh chứng | Biên bản kiểm thử đơn hàng đầu–cuối; đối soát tồn kho; báo cáo KPI cùng định nghĩa và nguồn dữ liệu. |

**Kết quả** thường thuộc một trong các nhóm: hiệu quả vận hành (thời gian, năng suất), chất lượng (sai sót, xử lý lại), khả năng quản trị (dữ liệu kịp thời, báo cáo đáng tin cậy), kiểm soát và tuân thủ (phê duyệt, phân quyền, truy vết), trải nghiệm khách hàng/nhân viên, hoặc khả năng mở rộng quy mô.

Mỗi kết quả nên đáp ứng tinh thần **SMART**: cụ thể, đo được, khả thi với nguồn lực và điều kiện hiện tại, gắn với ưu tiên kinh doanh và có thời hạn. “Tăng tính minh bạch dữ liệu” là định hướng; “95% giao dịch nhập–xuất kho thuộc phạm vi được ghi nhận trong ERP trong ngày phát sinh sau 60 ngày” là mục tiêu có thể kiểm tra.

Không nhầm lẫn giữa:

- **Deliverable (đầu ra):** đã triển khai phân hệ kho; đã hoàn thành tích hợp; đã đào tạo người dùng.
- **Outcome (kết quả vận hành):** giao dịch kho được ghi nhận đúng hạn; dữ liệu giảm sai lệch; người dùng xử lý công việc hiệu quả hơn.
- **Benefit (lợi ích):** giảm chi phí làm lại, giảm vốn bị giữ do tồn dư hoặc cải thiện dịch vụ khách hàng. Lợi ích tài chính chỉ ghi nhận khi có căn cứ tính và tránh đếm trùng.

## 4. Thiết kế bộ KPI có thể đo và có người chịu trách nhiệm

Một KPI nên được mô tả bằng bộ thông tin tối thiểu: tên và mục đích; công thức; tử số/mẫu số hoặc điểm đầu–cuối; đơn vị; phạm vi; baseline và kỳ đo; mục tiêu và thời điểm; nguồn dữ liệu; tần suất báo cáo; **chủ sở hữu nghiệp vụ**; điều kiện loại trừ và biện pháp kiểm tra chất lượng.

Các ví dụ sau **hoàn toàn giả định để học cách thiết kế chỉ số**, không phải cam kết hay số liệu thực tế của doanh nghiệp nào.

| Chỉ số | Baseline giả định | Mục tiêu giả định | Cách đo và chủ sở hữu |
|---|---:|---:|---|
| Tỷ lệ đơn hàng phải sửa vì sai tồn kho | 12% | ≤ 3% vào ngày thứ 90 sau go-live | Số đơn phải sửa do sai tồn / tổng đơn thuộc phạm vi × 100%; trưởng bộ phận bán hàng, đối chiếu với kho hằng tuần. |
| Thời gian khóa sổ tháng | 10 ngày làm việc | ≤ 5 ngày làm việc từ kỳ thứ ba sau go-live | Số ngày làm việc từ ngày cuối kỳ đến khi kế toán trưởng phê duyệt báo cáo khóa sổ; kế toán trưởng. |
| Tỷ lệ dòng kiểm kê có sai lệch | 4% | ≤ 1% vào cuối quý đầu vận hành | Số dòng hàng–vị trí có chênh lệch số lượng / tổng dòng được kiểm kê × 100%; quản lý kho. |
| Tỷ lệ giao dịch đúng quy trình ERP | Chưa đo tin cậy | ≥ 95% sau 60 ngày | Số giao dịch thuộc phạm vi hoàn tất theo quy trình ERP / toàn bộ giao dịch hợp lệ, kể cả xử lý ngoài hệ thống × 100%; chủ quy trình. |
| Thời gian phê duyệt đề nghị mua (P90) | 18 giờ làm việc | ≤ 8 giờ làm việc vào ngày thứ 90 | Từ lúc gửi đề nghị đủ thông tin đến quyết định duyệt/từ chối; trưởng bộ phận mua hàng. |

Chỉ tiêu chưa có baseline không nên bị hiểu thành “đã cải thiện 95%”; phải bổ sung phép đo trước triển khai hoặc xác định đây là **chỉ tiêu mức tuân thủ sau triển khai**, không tính phần trăm cải thiện. Các mốc 30/60/90 ngày cần căn theo ngày go-live thực tế và thời điểm quy trình đã có đủ khối lượng giao dịch để đánh giá.

### Chỉ tiêu dẫn dắt và chỉ tiêu kết quả

Để phát hiện vấn đề sớm, ghép chỉ tiêu kết quả với chỉ tiêu dẫn dắt:

| Chỉ tiêu kết quả | Chỉ tiêu dẫn dắt có liên quan |
|---|---|
| Giảm đơn bị sửa do sai tồn | Tỷ lệ giao dịch kho cập nhật trong ngày; tỷ lệ mã hàng không trùng lặp; tỷ lệ lỗi tích hợp chưa xử lý. |
| Khóa sổ đúng hạn | Tỷ lệ bút toán giữa phân hệ đã đối soát; số giao dịch chưa phân loại; số ngoại lệ tồn quá hạn. |
| Giảm thời gian phê duyệt | Tỷ lệ hồ sơ đủ dữ liệu ngay khi gửi; thời gian chờ ở từng cấp duyệt; tỷ lệ yêu cầu bị trả lại. |

Không tăng tốc bằng mọi giá. Ví dụ, rút ngắn phê duyệt nhưng làm tăng chi sai chính sách là cải thiện giả. Cần giữ **chỉ số bảo vệ** về độ chính xác, phân tách nhiệm vụ, quyền truy cập, chất lượng dữ liệu và số sự cố nghiêm trọng.

## 5. Ví dụ xuyên suốt: công ty phân phối triển khai ERP

Giả sử công ty có ba kho, phát sinh 1.000 đơn hàng mỗi tháng, đang dùng nhiều ứng dụng và bảng tính. Một phân tích ban đầu ghi nhận 12% đơn bị sửa vì sai thông tin tồn, 10 ngày làm việc để khóa sổ tháng và nhiều thao tác đối chiếu thủ công.

**Bản mô tả vấn đề đã làm rõ:**

> Trong ba tháng khảo sát giả định, trung bình 120 trên 1.000 đơn bán hàng mỗi tháng phải sửa sau xác nhận do tồn kho trên hệ thống không khớp với tồn có thể bán. Quy trình xuất kho ghi nhận chậm và danh mục mã hàng chưa thống nhất là hai nguyên nhân cần kiểm chứng. Việc sửa đơn làm tăng công xử lý, có nguy cơ giao trễ và ảnh hưởng thông tin công nợ.

**Mục tiêu kinh doanh đề xuất:** giảm tỷ lệ đơn phải sửa vì sai tồn từ 12% xuống tối đa 3% vào ngày thứ 90 sau go-live, với phạm vi ba kho và cùng quy tắc phân loại lỗi trước–sau. Trưởng bộ phận bán hàng chịu trách nhiệm kết quả; quản lý kho cùng chịu trách nhiệm độ chính xác của giao dịch nguồn.

**Giả định lợi ích:** nếu mỗi đơn bị sửa tốn 25 phút xử lý lại, thì khối lượng hiện tại là 1.000 × 12% × 25 / 60 = **50 giờ/tháng**. Khi đạt mục tiêu 3%, khối lượng còn 1.000 × 3% × 25 / 60 = **12,5 giờ/tháng**; thời gian có thể tiết kiệm là **37,5 giờ/tháng**. Với đơn giá lao động quy đổi giả định 120.000 đồng/giờ, giá trị thời gian tương đương **4,5 triệu đồng/tháng** hoặc **54 triệu đồng/năm** nếu quy mô và điều kiện giữ nguyên.

Đây là **ước tính khả năng tiết kiệm thời gian**, chưa phải tiết kiệm tiền mặt đã thực hiện. Muốn lập business case cần xét chi phí đầu tư, bản quyền, duy trì, tích hợp, làm sạch dữ liệu, đào tạo, hỗ trợ, thời gian gián đoạn và việc giờ công được tái sử dụng như thế nào. Không cộng thêm “lợi ích giảm nhân sự” nếu thực tế chỉ chuyển giờ công sang công việc khác.

### Từ mục tiêu đến quyết định triển khai

| Quyết định dự án | Mối liên hệ với vấn đề ban đầu |
|---|---|
| Lựa chọn giải pháp | Yêu cầu nhà cung cấp minh họa quy trình cập nhật tồn, giữ hàng, điều chỉnh và truy vết bằng giao dịch mẫu. |
| Khảo sát fit–gap | Xác minh tính năng nào đáp ứng sẵn, nơi nào phải sửa quy trình, cấu hình, tích hợp hoặc phát triển bổ sung. |
| Quản trị dữ liệu | Xử lý mã hàng trùng, đơn vị tính, kho/vị trí và quyền sở hữu danh mục trước khi di chuyển. |
| Tích hợp và phân quyền | Định nghĩa thời điểm đồng bộ, xử lý lỗi, quyền điều chỉnh tồn và nguyên tắc không tự phê duyệt giao dịch nhạy cảm. |
| Kiểm thử liên phòng ban | Chạy đơn hàng từ đặt hàng, giữ tồn, xuất hàng, lập hóa đơn đến ghi sổ và kiểm tra trường hợp hết hàng/hoàn trả. |
| Chuyển đổi hệ thống | Đối chiếu tồn đầu kỳ, đơn còn mở và giao dịch chưa hoàn tất; bố trí phương án xử lý sự cố khi go-live. |
| Hỗ trợ sau go-live | Theo dõi sai lệch tồn, đơn phải sửa và lỗi tích hợp, có chủ xử lý và thời hạn khắc phục. |

Như vậy, việc triển khai từng hạng mục không đứng riêng; mỗi quyết định phải có thể truy về vấn đề và kết quả đã ưu tiên.

## 6. Chọn phạm vi phù hợp và hóa giải xung đột mục tiêu

Không phải mọi yêu cầu phát sinh trong khảo sát đều cần thực hiện ở đợt đầu. Hãy đánh giá theo **mức ảnh hưởng kinh doanh, rủi ro, mức bắt buộc, tính phụ thuộc, chi phí và khả năng sẵn sàng**.

Ví dụ, bán hàng muốn cho phép chỉnh giá nhanh để phục vụ khách; tài chính cần kiểm soát biên lợi nhuận và phê duyệt giảm giá. Mục tiêu phù hợp có thể là “giảm thời gian phản hồi báo giá trong phạm vi chính sách, đồng thời 100% trường hợp vượt ngưỡng phải có phê duyệt và lưu dấu vết”. Chủ quy trình hai bên phải cùng thống nhất thay vì chỉ tối ưu chỉ số của một phòng.

| Mức ưu tiên | Cách quyết định | Ví dụ |
|---|---|---|
| Bắt buộc trước go-live | Thiếu sẽ ngăn giao dịch cốt lõi hoặc tạo rủi ro không chấp nhận được | Đối soát số dư đầu kỳ, phân quyền tối thiểu, tích hợp thiết yếu, kiểm thử đơn–kho–kế toán. |
| Quan trọng, lên lịch theo giai đoạn | Có lợi ích rõ nhưng có thể dùng biện pháp tạm thời được phê duyệt | Tự động hóa một báo cáo quản trị nâng cao. |
| Đề xuất để xem xét sau | Chưa có tác động đủ rõ hoặc thiếu dữ liệu định lượng | Cá nhân hóa màn hình ít được sử dụng. |

Quyết định phạm vi cần chỉ rõ chi nhánh, pháp nhân, nhóm người dùng, phân hệ, các giao dịch ngoại lệ và những hệ thống ngoài ERP tiếp tục sử dụng. Mọi mục tiêu bị loại khỏi đợt triển khai phải được ghi trong danh sách phạm vi hoãn, có chủ sở hữu và thời điểm xem xét lại; tránh hứa hẹn lợi ích của chức năng chưa triển khai.

### Các bên cần đồng thuận

- **Nhà tài trợ/ban điều hành:** phê duyệt mục tiêu, ngân sách, mức ưu tiên và đánh đổi.
- **Chủ quy trình nghiệp vụ:** xác nhận hiện trạng, baseline, KPI, quy tắc vận hành và nghiệm thu quy trình.
- **Tài chính/kế toán:** kiểm tra lợi ích định lượng, độ tin cậy sổ sách, kiểm soát và đối soát.
- **CNTT/kiến trúc và bảo mật:** đánh giá năng lực hệ thống, tích hợp, dữ liệu, phân quyền và khả năng hỗ trợ.
- **Người dùng chủ chốt:** xác nhận tình huống thực tế, giao dịch ngoại lệ và điều kiện sử dụng hằng ngày.
- **PMO/quản lý dự án:** duy trì liên kết giữa mục tiêu, phạm vi, yêu cầu, lịch, rủi ro và quyết định.

Một KPI phải có **một người chịu trách nhiệm chính** đối với kết quả, dù nhiều nhóm cùng phối hợp thực hiện. Trường hợp hai phòng ban đo khác nhau, cần chốt công thức và nguồn dữ liệu trước khi phê duyệt baseline.

## 7. Tách nghiệm thu triển khai khỏi đo lợi ích sau go-live

Nghiệm thu kỹ thuật và nghiệp vụ xác nhận hệ thống đủ điều kiện đưa vào sử dụng. Kết quả kinh doanh thường cần một khoảng vận hành thực tế để quan sát. Hai loại bằng chứng bổ trợ nhau nhưng không thay thế nhau.

| Thời điểm | Câu hỏi kiểm chứng | Ví dụ bằng chứng |
|---|---|---|
| Trước thiết kế/fit–gap | Vấn đề và mục tiêu đã được chủ quy trình thống nhất chưa? | Danh mục vấn đề có baseline, KPI, chủ sở hữu và phạm vi. |
| Trước nghiệm thu UAT | Giao dịch đầu–cuối và ngoại lệ có vận hành đúng không? | Kịch bản liên phòng ban đã chạy, lỗi nghiêm trọng được xử lý hoặc có phương án chấp thuận rõ ràng. |
| Trước chuyển đổi/go-live | Dữ liệu và kiểm soát có đủ tin cậy để vận hành không? | Biên bản đối soát số dư, tồn kho, đơn mở; kết quả phân quyền, tích hợp, sao lưu và diễn tập chuyển đổi. |
| 30 ngày sau go-live | Hệ thống có hoạt động ổn định và người dùng thực hiện đúng quy trình không? | Nhật ký sự cố, tỷ lệ xử lý trong ERP, giao dịch tồn đọng, lỗi dữ liệu. |
| 60–90 ngày sau go-live | Chỉ số kết quả có cải thiện so với baseline chưa? | Báo cáo KPI đối chiếu trước–sau, giải thích biến động, kế hoạch xử lý khoảng cách còn lại. |

Các ngưỡng chấp nhận tại go-live phải được thống nhất riêng cho từng dự án. Chẳng hạn, nếu yêu cầu “100% số dư đầu kỳ đã được đối soát”, nhóm dự án phải quy định đối tượng đối soát, sai lệch được phép, người ký xác nhận và cách xử lý các khoản còn treo. Không dùng một ngưỡng minh họa như tiêu chuẩn chung cho mọi doanh nghiệp.

Nếu sau 90 ngày KPI chưa đạt, hãy xem xét ba khả năng độc lập: hệ thống chưa đáp ứng đúng yêu cầu; quy trình/dữ liệu/người dùng chưa tuân thủ; hoặc baseline, mục tiêu và điều kiện kinh doanh thay đổi. Kiểm tra bằng dữ liệu trước khi quy kết nguyên nhân cho nhà cung cấp hoặc bộ phận sử dụng.

## 8. Tài liệu cần bàn giao để giữ mục tiêu xuyên suốt dự án

Nhóm triển khai nên lưu một **sổ đăng ký vấn đề và kết quả** có mã định danh duy nhất. Mỗi dòng tối thiểu gồm:

| Trường thông tin | Nội dung cần có |
|---|---|
| Mã và phạm vi | Ví dụ BG-01; luồng bán hàng–kho; ba kho; đơn bán hàng nội địa thuộc giai đoạn 1. |
| Vấn đề và bằng chứng | Mô tả ảnh hưởng, kỳ đo, giao dịch mẫu, đường dẫn/bộ dữ liệu nguồn. |
| Nguyên nhân và giả định | Nguyên nhân đã xác nhận; vấn đề còn cần khảo sát; bên chịu trách nhiệm kiểm chứng. |
| Kết quả, KPI và baseline | Công thức, nguồn, kỳ đo, mức hiện tại, mục tiêu và hạn đánh giá. |
| Người chịu trách nhiệm | Chủ quy trình, các nhóm phối hợp, người phê duyệt. |
| Phạm vi giải pháp | Năng lực ERP, thay đổi quy trình, dữ liệu, tích hợp, phân quyền và yêu cầu liên quan. |
| Điều kiện nghiệm thu | Kịch bản UAT, kết quả đối soát, mức độ sẵn sàng trước go-live, tiêu chí sau go-live. |
| Trạng thái lợi ích | Chưa đo, đang đo, đạt, chưa đạt; nguyên nhân chênh lệch và hành động tiếp theo. |

Ví dụ dòng liên kết rút gọn:

> **BG-01** → Sai tồn làm sửa đơn → KPI tỷ lệ sửa đơn ≤ 3%/90 ngày → yêu cầu chuẩn hóa mã hàng + cập nhật tồn + kiểm soát xác nhận → UAT đơn hàng đầu–cuối + đối soát tồn → chủ kết quả: trưởng bán hàng, phối hợp quản lý kho → báo cáo tuần sau go-live.

Mỗi khi phát sinh yêu cầu tùy chỉnh hoặc thay đổi phạm vi, quản lý dự án có thể hỏi: “Hạng mục này giúp KPI nào? Nếu bỏ, rủi ro kinh doanh nào tăng? Có cách nào thay đổi quy trình thay cho phát triển phần mềm?” Sổ đăng ký cũng giúp tránh nghiệm thu một tính năng mà không rõ ai cần và để làm gì.

## 9. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Ghi “triển khai ERP thành công” là mục tiêu duy nhất | Không biết có tạo giá trị sau go-live hay không | Đặt kết quả kinh doanh và KPI song song với cột mốc dự án. |
| Lấy yêu cầu tính năng làm vấn đề | Phạm vi phình to, dễ tùy chỉnh quá mức | Tìm bằng chứng tác động và nguyên nhân trước khi chọn chức năng. |
| KPI không có công thức, phạm vi hoặc baseline | Các nhóm báo cáo số khác nhau, không so sánh được | Chốt từ điển KPI và chủ sở hữu dữ liệu ngay giai đoạn khảo sát. |
| Chỉ đo phòng ban riêng lẻ | Tối ưu một bước nhưng tạo tồn đọng ở bước sau | Đo luồng đầu–cuối, thêm chỉ số chất lượng và kiểm soát. |
| Hứa toàn bộ lợi ích ngay ngày go-live | Kỳ vọng sai, đánh giá dự án thiếu công bằng | Phân biệt tiêu chí sẵn sàng, ổn định và kết quả theo 30/60/90 ngày. |
| Không gắn mục tiêu với dữ liệu, tích hợp và phân quyền | Dữ liệu thiếu tin cậy; vận hành phát sinh lỗi hoặc rủi ro kiểm soát | Đưa kiểm thử đối soát, tích hợp và quyền truy cập vào điều kiện nghiệm thu. |

## 10. Bài tập tự thực hành

**Tình huống giả định:** một doanh nghiệp thương mại nhận 2.000 đề nghị mua hàng mỗi quý. Nhân viên phản ánh “phê duyệt quá chậm”. Dữ liệu trích xuất cho thấy P90 thời gian từ lúc **nộp hồ sơ đủ thông tin** đến lúc có quyết định là 24 giờ làm việc. Khoảng 18% hồ sơ bị trả lại do thiếu mã nhà cung cấp hoặc trung tâm chi phí. Ban điều hành kỳ vọng P90 giảm xuống 10 giờ làm việc sau ba tháng vận hành ERP.

Yêu cầu:

1. Viết một câu phân biệt **hiện tượng**, **vấn đề kinh doanh** và **nguyên nhân cần xác minh**.
2. Xác định công thức, phạm vi, baseline, mục tiêu, thời hạn và chủ sở hữu cho KPI thời gian phê duyệt.
3. Đề xuất ít nhất hai biện pháp liên quan đến quy trình/dữ liệu và một tình huống UAT xuyên phòng ban.
4. Đề xuất một chỉ số bảo vệ để việc rút ngắn thời gian không làm mất kiểm soát chi tiêu.

### Gợi ý tự đối chiếu

Một phương án phù hợp sẽ mô tả hiện tượng “P90 phê duyệt là 24 giờ làm việc”, tác động như mua hàng chậm hoặc công việc bị tồn đọng **chỉ khi có bằng chứng tương ứng**, và coi dữ liệu thiếu là một nguyên nhân có cơ sở nhưng cần xác minh thêm thời gian chờ ở từng cấp phê duyệt. KPI có thể là **P90 số giờ làm việc từ lúc hồ sơ đủ thông tin được nộp đến quyết định cuối cùng, đối với đề nghị mua thuộc phạm vi đã chọn**, baseline 24 giờ, mục tiêu tối đa 10 giờ sau ba tháng, do trưởng bộ phận mua hàng sở hữu cùng chủ các cấp duyệt.

Biện pháp có thể gồm bắt buộc mã nhà cung cấp và trung tâm chi phí hợp lệ khi gửi, chuẩn hóa danh mục, định tuyến phê duyệt theo hạn mức và cảnh báo hồ sơ quá hạn. UAT nên kiểm tra từ người yêu cầu, mua hàng, quản lý ngân sách tới kế toán, cả trường hợp hồ sơ thiếu dữ liệu hoặc vượt hạn mức. Chỉ số bảo vệ có thể là **100% đề nghị vượt ngưỡng được người có thẩm quyền phê duyệt**, có nhật ký truy vết.

## 11. Điểm kiểm tra trước khi khóa mục tiêu

Trước khi chuyển sang lựa chọn giải pháp và khảo sát fit–gap, hãy tự kiểm tra:

1. Mỗi vấn đề quan trọng đã có bằng chứng thực tế, phạm vi và người chịu trách nhiệm chưa?
2. Đã tách triệu chứng, nguyên nhân cần xác minh, kết quả mong muốn và giải pháp dự kiến chưa?
3. Mỗi KPI đã có công thức, baseline hoặc kế hoạch đo, nguồn dữ liệu, mục tiêu và thời điểm chưa?
4. Các phòng ban liên quan có thống nhất quy trình đầu–cuối và các chỉ số bảo vệ chưa?
5. Mục tiêu đã được liên kết với yêu cầu về dữ liệu, tích hợp, phân quyền, UAT, chuyển đổi và hỗ trợ vận hành chưa?
6. Đã chỉ rõ điều kiện nghiệm thu trước go-live và cách theo dõi lợi ích sau go-live chưa?

Khi trả lời được các câu hỏi này, doanh nghiệp có cơ sở đánh giá phương án ERP và điều hành dự án bằng **giá trị vận hành cần đạt**, đồng thời có đủ bằng chứng để kiểm tra liệu thay đổi sau triển khai thực sự giải quyết vấn đề đã đặt ra.
