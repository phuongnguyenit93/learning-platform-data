# Kiểm chứng thiếu linh kiện, hủy xác nhận hoặc mở lại lệnh rồi đối chiếu settlement với chi phí và lịch sử thiết bị

Một lệnh bảo trì không được coi là đúng chỉ vì màn hình hiện “đã hoàn thành” hoặc số dư bằng 0. Người kiểm thử cần chứng minh được ba việc: vật tư và công thực sự đã ghi đúng; các thao tác sửa sai không làm mất hoặc nhân đôi nghiệp vụ; và chi phí đã được chuyển đến đúng đối tượng nhận mà lịch sử thiết bị vẫn phản ánh đúng công việc.

Bài này dùng nhánh bảo trì của tình huống NM-06. Mục tiêu là kiểm chứng các ngoại lệ trên lệnh PM-22, không hướng dẫn vận hành thiết bị và không thực hiện thao tác trên hệ thống sản xuất. Các ca thay đổi dữ liệu phải chạy trên bản sao kiểm thử được phép, có khả năng khôi phục riêng từng nhánh.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt thiếu vật tư theo ngày yêu cầu với số lượng còn trong kho sau khi đã thực hiện xuất, trả.
- Chọn đúng đối tượng cần hủy: xác nhận công, chứng từ vật tư, hoàn thành kỹ thuật hay settlement.
- Theo dấu chứng từ gốc, chứng từ hủy và chứng từ ghi lại, thay vì xóa dấu vết để số cuối “trông đúng”.
- Đối chiếu chi phí PM-22 với CC-01 trước và sau khi sửa xác nhận công.
- Kiểm tra lịch sử EQ-01 tại FL-01 mà không biến giờ nhập bù hoặc giờ công thành thời gian dừng máy thực tế.
- Thiết kế điều kiện đạt độc lập cho luồng thuận, thiếu phụ tùng, hủy xác nhận và mở lại lệnh.

## 2. Dữ kiện nền và ranh giới tình huống

### 2.1. Hồ sơ bảo trì được sử dụng

| Thuộc tính | Dữ kiện của bài |
|---|---|
| Nhà máy, kỳ | NM01, tháng 06/2026, giờ Việt Nam |
| Thiết bị, vị trí | EQ-01 tại FL-01 |
| Mốc bảo dưỡng | 2.000 giờ |
| Số đo đã thấy ở lần kiểm tra cuối 21/06 | 1.995 giờ |
| Số đo mới | 2.001 giờ, đo lúc 16:00 ngày 21/06 |
| Thời điểm nhập bù số đo mới | 08:00 ngày 22/06 |
| Thời điểm kiểm tra lại điều kiện gọi lệnh | 08:15 ngày 22/06 |
| Thông báo, lệnh | BT-22 → PM-22 |
| Khoảng dừng đã được duyệt | 12:00–13:00 ngày 22/06 |
| Vật tư | Đặt trước và xuất 2 phụ tùng, 150.000 đồng/chiếc; sau đó trả 1 |
| Công nội bộ | 1,5 giờ × 200.000 đồng/giờ, gồm 30 phút chuẩn bị ngoài khoảng dừng |
| Dịch vụ | 250.000 đồng, xác nhận sau hoàn tất kỹ thuật và trước đóng nghiệp vụ |
| Đối tượng nhận settlement | CC-01 |
| Thuế | Bỏ qua |

Số đo được nhập bù giải thích vì sao hai lần kiểm tra điều kiện gọi lệnh có kết quả khác nhau. Nó không chứng minh hệ thống đã nhìn thấy 2.001 giờ từ cuối ngày 21/06. Tương tự, khoảng dừng được duyệt là kế hoạch; đề chưa cho giờ bắt đầu và kết thúc dừng máy thực tế.

### 2.2. Những gì không được cộng vào PM-22

Không đưa giá thành MO-06, chi phí làm lại, chi phí ME-20 hoặc doanh thu đơn bán vào lệnh bảo trì. Các nhánh đó độc lập với PM-22. Đối tượng nhận trong bài là CC-01, không phải một lệnh sản xuất đã chốt giá thành.

Không đổi 1,5 giờ công thành 1,5 giờ dừng máy. Phần chuẩn bị 0,5 giờ nằm ngoài khoảng dừng đã duyệt. Bài cũng không cung cấp bằng chứng để kết luận dừng máy thực tế đúng một giờ.

### 2.3. Giả định kỹ thuật cho phép thử có số tiền xác định

Các phép đối chiếu bên dưới sử dụng một cấu hình thử được khai báo rõ:

1. Hai phụ tùng được xuất bằng chứng từ vật tư riêng, không backflush từ xác nhận công.
2. Một xác nhận công ghi đủ 1,5 giờ, được định giá cố định 200.000 đồng/giờ trong phép thử.
3. Dịch vụ được ghi chi phí một lần khi nghiệm thu; hóa đơn khớp không phát sinh thêm chi phí cho lệnh.
4. Settlement thủ công theo kỳ được dùng làm đường cơ sở, với người nhận CC-01 và không có khoản chi phí khác.
5. Các chứng từ sửa sai trong ví dụ cùng thuộc kỳ thử được phép của tháng 06/2026.

Đây là giả định của bài kiểm thử, không phải mô tả mọi triển khai SAP. Nếu hệ thống dùng định giá công khác, settlement theo sự kiện, nhiều ledger hoặc quy trình dịch vụ khác, cần ghi lại cấu hình và thay giá trị kỳ vọng tương ứng trước khi chạy. Không trộn kết quả của hai cơ chế settlement vào cùng một bảng.

## 3. Bốn thao tác khác nhau phải được kiểm chứng riêng

| Thao tác | Đối tượng tác động chính | Không được tự suy ra |
|---|---|---|
| Hủy xác nhận công | Xác nhận đã ghi và phần ghi nhận liên quan | Mọi chứng từ vật tư nhập tay đều tự hủy |
| Hủy hoàn thành kỹ thuật | Trạng thái hoàn thành kỹ thuật của lệnh | Công cũ, vật tư cũ hoặc settlement cũ biến mất |
| Hủy settlement | Chứng từ chuyển chi phí đã quyết toán | Công việc bảo trì chưa từng xảy ra |
| Hủy/đảo chứng từ vật tư | Chứng từ xuất hoặc trả được chọn | Xác nhận công và dịch vụ cũng bị hủy |

Một ca thử sai phổ biến là hủy TECO rồi mong chi phí trở về 0. Đó là nhầm trạng thái thực hiện với bút toán chi phí. Khi sửa một lỗi, phải xác định loại lỗi và chứng từ liên quan trước, sau đó mới quyết định thao tác nào cần thiết.

Hoàn thành kỹ thuật có thể được hủy để lệnh tiếp tục được xử lý. SAP mô tả việc khôi phục trạng thái trước TECO và xây dựng lại nhu cầu năng lực, reservation; vì vậy phải kiểm tra lại nhu cầu còn mở, không chỉ nhìn dòng trạng thái. [SAP Learning: Completing Notifications and Orders](https://learning.sap.com/courses/exploring-business-processes-in-sap-s-4hana-asset-management/completing-notifications-and-orders_c6be4198-202f-4b3d-bba7-e2069b460e70).

## 4. Lập bộ bằng chứng trước khi tạo lỗi

### 4.1. Khóa liên kết nghiệp vụ

Chuỗi truy vết tối thiểu:

~~~text
EQ-01 tại FL-01
  └─ Thông báo BT-22
      └─ Lệnh PM-22
          ├─ Dòng phụ tùng → reservation → xuất 2 → trả 1
          ├─ Công đoạn → xác nhận 1,5 giờ → chi phí công
          ├─ Dịch vụ → nghiệm thu → hóa đơn khớp
          └─ Settlement rule → chứng từ settlement → CC-01
~~~

Ghi số chứng từ thực tế do hệ thống tạo. Các nhãn như “xuất 2” hay “xác nhận gốc” trong bài chỉ là tên mô tả, không phải số chứng từ SAP có sẵn.

Với từng bằng chứng, lưu tối thiểu:

| Nhóm | Trường cần giữ để đối chiếu |
|---|---|
| Lệnh | Số lệnh, loại lệnh, plant, EQ-01, FL-01, trạng thái hệ thống và trạng thái người dùng |
| Vật tư | Mã phụ tùng trong bản thử, đơn vị, kho, số lượng có dấu, ngày ghi sổ, lệnh nhận chi phí, chứng từ gốc/hủy |
| Công | Công đoạn, số xác nhận, số lần xác nhận, giờ công, ngày thực hiện, ngày ghi sổ, cờ hủy, chi phí |
| Dịch vụ | Tham chiếu mua/nhận dịch vụ, giá trị nghiệm thu, hóa đơn, đối tượng chịu chi phí |
| Settlement | Kỳ, năm, ledger/phạm vi nếu có, người nhận, số tiền có dấu, chứng từ gốc/hủy |
| Lịch sử | Thông báo, đối tượng kỹ thuật, ngày tham chiếu, dữ liệu thực hiện và lịch sử thay đổi trạng thái |

Ảnh chụp chỉ có tổng tiền không đủ để chứng minh tính duy nhất. Cần giữ tham chiếu để biết hai dòng giống nhau là hai nghiệp vụ thật, một cặp gốc/hủy hay bản ghi lặp.

### 4.2. Quy ước dấu

Trong bảng kiểm thử:

- Chi phí phát sinh vào PM-22 mang dấu dương.
- Hoàn trả hoặc hủy chi phí đã ghi mang dấu âm.
- “Settlement lũy kế” là giá trị ròng đã chuyển từ lệnh sang CC-01.
- Số dư lệnh được tính bằng chi phí ròng nguồn trừ settlement lũy kế.

Quy ước này phục vụ đối chiếu. Màn hình kế toán thực tế có thể trình bày bên nợ/bên có khác nhau; phải quy đổi thống nhất trước khi cộng.

## 5. Đường cơ sở: chứng minh 700.000 đồng trước khi thử ngoại lệ

### 5.1. Đối chiếu theo nghiệp vụ nguồn

| Nghiệp vụ | Lượng | Chi phí vào PM-22 |
|---|---:|---:|
| Xuất phụ tùng | +2 chiếc | +300.000 |
| Trả phụ tùng | −1 chiếc | −150.000 |
| Công nội bộ | +1,5 giờ | +300.000 |
| Nghiệm thu dịch vụ | Theo hồ sơ dịch vụ | +250.000 |
| Hóa đơn khớp sau nghiệm thu đã ghi chi phí | Không ghi thêm dịch vụ | 0 |
| **Chi phí ròng** | **1 phụ tùng tiêu hao ròng** | **700.000** |

Các phép tính độc lập:

~~~text
Vật tư ròng = (2 - 1) × 150.000 = 150.000
Công nội bộ = 1,5 × 200.000 = 300.000
Dịch vụ     = 250.000
Tổng        = 150.000 + 300.000 + 250.000 = 700.000 đồng
~~~

Không lấy số lượng còn thiếu trong reservation làm số lượng đã tiêu hao. Cũng không lấy hai chiếc đã xuất làm tiêu hao ròng sau khi đã có chứng từ trả một chiếc.

### 5.2. Đối chiếu settlement

| Mốc | Chi phí ròng nguồn | Settlement lũy kế | Số dư PM-22 | CC-01 nhận từ PM-22 |
|---|---:|---:|---:|---:|
| Đủ nghiệp vụ nguồn, chưa settlement | 700.000 | 0 | 700.000 | 0 |
| Sau settlement đầy đủ | 700.000 | 700.000 | 0 | 700.000 |

Settlement chuyển chi phí đến người nhận, không tạo thêm một lần chi phí bảo trì. Không cộng “700.000 chi phí lệnh” với “700.000 đã settlement” để báo tổng chi phí 1.400.000.

Tài liệu SAP phân biệt chi phí tập hợp trên lệnh với việc chuyển chi phí khi settlement; settlement theo kỳ cũng đòi hỏi đọc đúng kỳ được chọn. [SAP Help: Settlement of an Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/efc7922405fd4d56b7571930c5eaa798/ccc9b65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

**Điểm chặn:** nếu đường cơ sở không khớp 700.000, chưa chạy ca hủy/mở lại. Trước hết tìm chênh lệch ở xuất trả, giờ công, định giá, dịch vụ hoặc khoản hạch toán ngoài phạm vi.

## 6. Ca A: thiếu linh kiện trước khi thực hiện

### 6.1. Tạo nhánh thử độc lập

Khôi phục bản sao về trước xuất vật tư. Giữ nhu cầu kế hoạch PM-22 là 2 phụ tùng. Chỉ trong nhánh gây lỗi này, giới hạn lượng khả dụng cho đúng dòng phụ tùng tại ngày yêu cầu còn 1 chiếc.

Đề nền không quy định tồn đầu toàn kho của phụ tùng. Vì vậy “khả dụng 1 chiếc” là dữ liệu gây lỗi của nhánh thử, không phải dữ kiện để sửa lại đường cơ sở.

Giữ nguyên:

- Thông báo BT-22 và thiết bị EQ-01.
- Khoảng dừng đã duyệt 12:00–13:00.
- Nhu cầu hai phụ tùng trước thực hiện.
- Các điều kiện lựa chọn plant, kho, ngày yêu cầu và đơn vị tính trong phạm vi thử.

### 6.2. Các bước kiểm chứng

1. Chạy kiểm tra khả dụng cho lệnh hoặc dòng vật tư bằng chức năng của phiên bản đang thử.
2. Lưu kết quả kiểm tra cùng thời điểm chạy và ngày nhu cầu.
3. Đối chiếu nhu cầu 2 với khả dụng 1; thiếu 1.
4. Kiểm tra hành vi release theo cấu hình: có thể chặn, cảnh báo hoặc cho phép theo quyền/quy tắc đã định.
5. Kiểm tra người lập kế hoạch chưa coi thông báo cảnh báo là bằng chứng linh kiện đã có tại vị trí làm việc.
6. Trên bản thử, bổ sung đủ khả dụng hoặc đổi kế hoạch theo phê duyệt; chạy lại kiểm tra.
7. Chỉ sau đó mới tiếp tục luồng đã được phép.

SAP nêu rằng kiểm tra khả dụng vật tư khi release lệnh bảo trì phụ thuộc thiết lập Customizing. Vì vậy ca thử phải ghi kỳ vọng của cấu hình cụ thể, không áp đặt rằng mọi hệ thống đều bắt buộc chặn release khi thiếu một chiếc. [SAP Help: Checking Stock Material Availability](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/efc7922405fd4d56b7571930c5eaa798/66c8b65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2023.latest).

### 6.3. Điều kiện đạt và lỗi cần bắt

| Kiểm tra | Kỳ vọng |
|---|---|
| Số lượng | Nhu cầu 2, khả dụng 1, thiếu 1 trong phạm vi ngày/kho thử |
| Release | Đúng hành vi được cấu hình, có log hoặc thông báo tương ứng |
| Chi phí | Không phát sinh 300.000 chỉ vì tạo reservation hoặc báo thiếu |
| Khôi phục khả dụng | Có kiểm tra lại, không dùng kết quả cũ làm bằng chứng đã đủ |
| Lịch | Không tự kéo dài khoảng dừng hoặc tự chen vào lịch sản xuất khác |
| Luồng hoàn tất sau khôi phục | Xuất 2, trả 1; không thêm lần xuất chỉ vì kiểm tra khả dụng lặp |

Nếu cần dời việc bảo trì vì linh kiện chưa đến, đó là thay đổi kế hoạch cần phê duyệt. Không biến việc “được phép release có cảnh báo” thành khẳng định rằng công việc có thể thực hiện đúng lịch.

## 7. Ca B: hủy xác nhận công, không hủy nhầm vật tư nhập riêng

### 7.1. Phân biệt phạm vi hủy

Đối với cấu hình nền, chi phí công 300.000 xuất phát từ xác nhận 1,5 giờ. Hai chứng từ xuất/trả phụ tùng được ghi riêng. Do đó khi hủy đúng xác nhận công, cần kiểm tra phần công được đảo nhưng không mặc định các chứng từ vật tư độc lập cũng bị đảo.

SAP mô tả rằng khi hủy time completion confirmation, vật tư backflush đã được xuất tự động cùng xác nhận cũng được hủy. Đây là lý do phải xác định có backflush hay không trước khi đọc kết quả, thay vì áp dụng một kỳ vọng cho mọi cấu hình. [SAP Help: Cancellation of a Time Completion Confirmation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e72f747389b340229f7fa343975bfa57/9929bf53d25ab64ce10000000a174cb4.html).

### 7.2. Nhánh B1: hủy trước settlement

Khởi đầu ở mốc đủ nghiệp vụ nguồn 700.000 nhưng chưa settlement.

1. Tìm đúng xác nhận 1,5 giờ của PM-22 và công đoạn liên quan.
2. Đối chiếu số xác nhận và trạng thái hiện tại, tránh chọn dòng hủy cũ.
3. Thực hiện hủy trên bản thử, nhập lý do theo quy trình.
4. Đọc lại xác nhận gốc và bản hủy.
5. Kiểm tra 1,5 giờ gốc và −1,5 giờ hủy có tổng ròng 0.
6. Kiểm tra chi phí công 300.000 và −300.000 có tổng ròng 0 theo đơn giá cố định của fixture.
7. Kiểm tra xuất 2, trả 1 vẫn giữ nguyên vì không thuộc giao dịch backflush trong nhánh này.

Kết quả tạm thời:

~~~text
Vật tư ròng: 150.000
Công ròng:         0
Dịch vụ:     250.000
Tổng nguồn:  400.000 đồng
~~~

Sau đó ghi lại một xác nhận đúng 1,5 giờ. Bộ bằng chứng cuối phải giải thích được:

~~~text
Giờ công:    +1,5 - 1,5 + 1,5 = 1,5 giờ ròng
Chi phí công:+300.000 - 300.000 + 300.000 = 300.000
Tổng nguồn: 150.000 + 300.000 + 250.000 = 700.000
~~~

Tồn tại ba dòng trong lịch sử không có nghĩa đã làm ba lần. Cần xét liên kết gốc/hủy/ghi lại và giá trị ròng.

### 7.3. Kiểm tra thao tác lặp

Thử yêu cầu hủy lại cùng xác nhận đã hủy theo chức năng và quyền của bản thử. Điều kiện đạt là không phát sinh thêm một khoản −300.000 ngoài nghiệp vụ hợp lệ. Lưu phản hồi cụ thể của hệ thống thay vì tự đặt trước mã lỗi.

Tương tự, khi người dùng tải lại màn hình hoặc gửi lại thao tác ghi xác nhận, phải kiểm tra số xác nhận thực tế và các dòng chi phí. Một dòng mới +300.000 không được xem là “chỉ làm mới giao diện”.

### 7.4. Điều gì thay đổi nếu có backflush?

Đây chỉ là câu hỏi so sánh cấu hình, không phải bổ sung giao dịch vào PM-22 nền:

- Nếu vật tư được ghi tự động cùng xác nhận, kiểm tra cả chứng từ vật tư đảo do hủy xác nhận.
- Nếu vật tư được ghi độc lập, đối chiếu riêng chứng từ vật tư và không tự tạo đảo vật tư lần hai.
- Nếu hủy tự động đã thất bại hoặc còn lỗi xử lý, chưa kết luận chi phí ròng đúng chỉ từ trạng thái xác nhận.

Không chạy cả một lần đảo tự động lẫn một lần đảo tay cho cùng nghiệp vụ mà không đối chiếu tham chiếu.

## 8. Ca C: đã settlement rồi mới hủy xác nhận

### 8.1. Tại sao số dư âm có thể xuất hiện?

Khởi đầu từ đường cơ sở đã settlement đủ:

~~~text
Chi phí nguồn = 700.000
Settlement lũy kế = 700.000
Số dư PM-22 = 0
CC-01 nhận = 700.000
~~~

Hủy xác nhận công làm nguồn giảm 300.000 trong mô hình thử. Nếu chưa có một bút toán điều chỉnh settlement tương ứng, bảng cầu nối sẽ là:

| Mốc | Nguồn ròng | Settlement lũy kế | Số dư PM-22 | CC-01 nhận ròng |
|---|---:|---:|---:|---:|
| Trước hủy | 700.000 | 700.000 | 0 | 700.000 |
| Sau hủy công, trước điều chỉnh settlement | 400.000 | 700.000 | −300.000 | 700.000 |

Đây là trạng thái trung gian cần giải thích, không phải mục tiêu hoàn tất. Nó cho biết bên nguồn đã đổi nhưng bên nhận chưa phản ánh cùng thay đổi.

Nếu hệ thống đang dùng cơ chế tự động tạo bút toán điều chỉnh ngay theo sự kiện, có thể không quan sát được mốc trung gian này. Khi đó đọc bút toán thực tế và dựng cầu nối theo cơ chế đã khai báo, không kết luận hệ thống lỗi vì thiếu đúng một ảnh màn hình.

### 8.2. Hai đường sửa khác nhau, không cộng cả hai

**Đường 1: hủy nhầm xác nhận, sau đó ghi lại đúng toàn bộ 1,5 giờ.**

Nếu chưa điều chỉnh settlement ở giữa, nguồn cuối trở lại 700.000 và settlement lũy kế vẫn 700.000. Số dư cuối 0. Việc chạy lại settlement không được làm CC-01 nhận thêm toàn bộ 700.000 lần nữa.

**Đường 2: chứng minh riêng trạng thái công đã hủy là kết quả cần giữ.**

Trong nhánh độc lập này, nguồn hợp lệ là 400.000. Cần điều chỉnh quyết toán để CC-01 nhận ròng 400.000 và số dư PM-22 về 0. Ví dụ cầu nối theo mô hình có bút toán điều chỉnh −300.000:

~~~text
Nguồn cuối = 400.000
Settlement lũy kế mới = 700.000 - 300.000 = 400.000
Số dư = 400.000 - 400.000 = 0
~~~

Không tuyên bố mọi hệ thống đều phải sinh đúng một bút toán −300.000 bằng cùng một nút. Cách điều chỉnh có thể là chạy settlement phù hợp, hủy rồi chạy lại, hoặc cơ chế theo sự kiện. Chọn đúng đường theo thiết kế đã được xác nhận, lưu đầy đủ log và chứng từ.

### 8.3. Khi nào cần hủy settlement?

Không hủy settlement chỉ vì thấy một dòng lịch sử mới. Trước hết xác định:

- Nghiệp vụ nguồn nào sai?
- Người nhận hoặc phân bổ có sai không?
- Kỳ và ledger nào bị ảnh hưởng?
- Có settlement tiếp theo hoặc bút toán downstream liên quan không?
- Quy trình được duyệt yêu cầu điều chỉnh chênh lệch hay hủy rồi chạy lại?

Nếu thật sự phải hủy nhiều lần settlement trong cùng kỳ, SAP hướng dẫn hủy theo thứ tự ngược, bắt đầu từ lần cuối. Không chọn một lần cũ tùy ý rồi bỏ qua liên kết với các lần sau. [SAP Help: Actual Settlement (KO88/CO88H)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/45d1b70f5f81400d90dca9a767eb5c30.html?locale=en-US).

Trong bài này không tự mở kỳ kế toán, đổi ledger, sửa receiver hay ghi bù thủ công để ép số dư về 0. Nếu thao tác bị chặn vì trạng thái hoặc kỳ, lưu thông báo, xác định điều kiện còn thiếu và chuyển đúng người có trách nhiệm theo quy trình thử.

## 9. Ca D: mở lại lệnh nhưng không tạo lại công việc đã ghi

### 9.1. Khởi điểm và thứ tự kiểm tra

Khôi phục bản sao PM-22 đã TECO, có các chứng từ nguồn hợp lệ. Trước khi hủy TECO, ghi lại:

- Trạng thái hệ thống và trạng thái người dùng.
- Nhu cầu vật tư còn mở, cờ hoàn tất và các reservation.
- Nhu cầu năng lực cùng ngày/giờ liên quan.
- Chi phí nguồn, settlement lũy kế và số dư.
- Thông báo BT-22 đã hoàn thành riêng hay chưa.
- Tham chiếu thiết bị và dữ liệu lịch sử đã có.

Sau khi hủy TECO:

1. Đọc lại trạng thái và lịch sử thay đổi.
2. Đối chiếu các nhu cầu được xây dựng lại.
3. Kiểm tra chứng từ vật tư, công, dịch vụ cũ vẫn truy được.
4. Kiểm tra chi phí không tăng chỉ vì đổi trạng thái.
5. Kiểm tra tình trạng thông báo BT-22 riêng, không giả định hủy TECO tự hủy mọi trạng thái của thông báo.
6. Chỉ lập việc bổ sung nếu tồn tại công việc mới được phê duyệt.

### 9.2. Cẩn thận với reservation sau trả vật tư

PM-22 đã kế hoạch 2, xuất 2 và trả 1. Số tiêu hao ròng là 1 nhưng không đủ thông tin để tự kết luận “vẫn cần xuất thêm 1”.

Chiếc trả về có thể là phần không dùng đến. Kết quả nghiệp vụ nền vẫn là tiêu hao một chiếc và chi phí vật tư 150.000. Sau khi mở lại lệnh, kiểm tra cờ hoàn tất xuất, số lượng còn mở và quyết định nhu cầu của người lập kế hoạch. Không tự động tạo một lần xuất bổ sung để làm reservation “đẹp” nếu thực tế công việc đã xong.

Nếu có nhu cầu bổ sung được duyệt trong một nhánh khác, phải khai báo nó như nghiệp vụ mới và tính lại kỳ vọng. Không ngầm đưa nó vào tổng 700.000 của nhánh nền.

### 9.3. TECO không đồng nghĩa đã khóa mọi khoản chi phí

Trong fixture, dịch vụ 250.000 được xác nhận sau TECO nhưng trước đóng nghiệp vụ. Vì thế không được bắt lỗi chỉ vì khoản dịch vụ đến sau mốc hoàn thành kỹ thuật. Cần kiểm tra giao dịch đó có được phép theo trạng thái, quyền và quy trình thử, cùng tham chiếu đúng PM-22.

Đóng nghiệp vụ khác với TECO. SAP quy định điều kiện như đã settlement, số dư bằng 0 và không còn cam kết mua hàng mở; sau đóng nghiệp vụ, lệnh không còn nhận thêm postings. Kiểm thử phải phân biệt hai mức hoàn thành này. [SAP Help: Business Completion of an Order](https://help.sap.com/doc/b183ce53118d4308e10000000a174cb4/700_SFIN3E%20006/en-US/c3c9b65334e6b54ce10000000a174cb4.html).

Nếu PM-22 đã đóng nghiệp vụ, không coi thao tác hủy TECO đơn lẻ là quy trình mở lại đầy đủ. Xác định trạng thái cần hủy, quyền hạn, kỳ và phê duyệt trước khi thử tiếp. Không hướng dẫn người học bỏ qua kiểm soát đóng kỳ.

## 10. Đối chiếu với lịch sử EQ-01

### 10.1. Ba loại thời gian không được hoán đổi

| Loại thời gian | Giá trị trong đề | Dùng để chứng minh |
|---|---|---|
| Thời điểm đo | 16:00 ngày 21/06 | Khi thiết bị được đo 2.001 giờ |
| Thời điểm ghi hệ thống | 08:00 ngày 22/06 | Khi số đo nhập bù có thể được hệ thống nhìn thấy |
| Thời điểm kiểm tra điều kiện | Cuối 21/06 và 08:15 ngày 22/06 | Vì sao lần trước chưa thấy đến hạn, lần sau thấy đến hạn |
| Khoảng dừng đã duyệt | 12:00–13:00 ngày 22/06 | Khung kế hoạch bảo trì |
| Thời gian công | 1,5 giờ, có 0,5 giờ chuẩn bị ngoài khoảng dừng | Cơ sở định giá công trong fixture |
| Dừng máy thực tế | Chưa có dữ kiện | Không được tự điền bằng một giá trị đã biết khác |

Hủy xác nhận không được xóa chứng từ đo hoặc thay ngày đo để làm lịch sử “khớp” với ngày ghi sổ. Mở lại lệnh cũng không chứng minh thiết bị phát sinh thêm một lần hỏng.

### 10.2. Kiểm tra hai chiều

**Từ thiết bị sang tài chính:**

EQ-01 → hồ sơ BT-22/PM-22 → vật tư, xác nhận, dịch vụ → chi phí ròng → settlement CC-01.

**Từ tài chính về thiết bị:**

Khoản nhận trên CC-01 → chứng từ settlement → PM-22 → nghiệp vụ nguồn → BT-22 → EQ-01 tại FL-01.

Nếu chỉ đọc chiều thứ nhất, có thể bỏ sót CC-01 nhận thêm lần nữa. Nếu chỉ đọc chiều thứ hai, có thể bỏ sót một xác nhận công bị ghi lặp nhưng chưa settlement.

### 10.3. Điều kiện toàn vẹn của lịch sử

- Lịch sử giữ được xác nhận gốc, hủy và ghi lại; không coi số dòng thô là số lần bảo trì.
- Tham chiếu thiết bị và vị trí đúng theo dữ liệu của bài.
- Lý do mở lại và các mốc trạng thái có thể kiểm tra.
- Không tự kết luận có thay đổi vị trí hay thay thiết bị nếu đề không cung cấp.
- Công việc, tiêu hao vật tư và số dư tài chính được giải thích ở cùng một mốc chụp.
- Một báo cáo lịch sử đã lưu trước khi sửa sai không được dùng như bằng chứng trạng thái mới nếu chưa đọc lại dữ liệu.

## 11. Bộ ca kiểm thử tối thiểu

Mỗi ca dưới đây khởi tạo từ bản sao được chỉ rõ, không chạy nối tiếp mọi ca trên một PM-22 duy nhất rồi cộng tất cả phát sinh.

| Mã | Điểm bắt đầu | Hành động thử | Kỳ vọng cần chứng minh |
|---|---|---|---|
| TC-01 | Chưa xuất vật tư | Đặt khả dụng 1 khi nhu cầu 2 | Thiếu 1; release theo cấu hình; chưa có chi phí tiêu hao |
| TC-02 | Sau TC-01 trên bản sao | Khôi phục đủ khả dụng và kiểm tra lại | Kết quả mới đủ, có dấu thời điểm chạy lại |
| TC-03 | Nguồn đầy đủ, chưa settlement | Đối chiếu xuất 2, trả 1, công, dịch vụ | Nguồn 700.000 |
| TC-04 | Như TC-03 | Hủy xác nhận 1,5 giờ | Nguồn 400.000; vật tư ròng vẫn 150.000 |
| TC-05 | Sau hủy công | Ghi lại đúng 1,5 giờ | Công ròng 1,5 giờ; nguồn 700.000 |
| TC-06 | Xác nhận đã hủy | Yêu cầu hủy lại cùng tham chiếu | Không phát sinh thêm hủy hợp lệ lần hai |
| TC-07 | Đã settlement 700.000 | Hủy công và đọc cầu nối | Nguồn 400.000; mọi điều chỉnh settlement được giải thích |
| TC-08 | Nhánh giữ kết quả hủy công | Điều chỉnh settlement theo cơ chế đã chọn | CC-01 nhận ròng 400.000; số dư 0 |
| TC-09 | Đã settlement, sau đó ghi lại công đúng | Đối chiếu và chạy lại settlement phù hợp | CC-01 cuối nhận 700.000, không 1.400.000 |
| TC-10 | PM-22 đã TECO | Hủy TECO | Nhu cầu/trạng thái được kiểm tra lại; chi phí không tăng vì mở lại |
| TC-11 | TECO, dịch vụ chưa nghiệm thu | Ghi dịch vụ hợp lệ rồi nhận hóa đơn khớp | Chi phí dịch vụ tổng 250.000, không 500.000 |
| TC-12 | Chuẩn bị đóng nghiệp vụ | Kiểm tra số dư và cam kết còn mở | Chưa đóng nếu điều kiện chưa đủ; lưu log |
| TC-13 | Kết quả cuối đã sửa đúng | Đối chiếu EQ-01 với CC-01 hai chiều | Đủ chuỗi tham chiếu và lịch sử sửa sai |

Bổ sung ca quyền truy cập theo hệ thống thử: người chỉ được xem không được thực hiện hủy; người được hủy không mặc nhiên có quyền mở kỳ hoặc thay settlement rule. Ghi nhận kết quả thực tế, không giả định vai trò từ tên tài khoản.

## 12. Bài thực hành tự làm

### 12.1. Yêu cầu

Dùng dữ kiện PM-22 và các giả định kỹ thuật ở mục 2.3. Không xem phần tự đối chiếu trước khi lập bảng.

1. Tính chi phí nguồn của đường cơ sở và số tiền CC-01 nhận sau settlement.
2. Trong nhánh thiếu vật tư, chỉ có 1 chiếc khả dụng trước thực hiện. Xác định thiếu bao nhiêu và chỉ ra vì sao không dùng “tiêu hao ròng 1 chiếc” để kết luận đủ ngay từ đầu.
3. Hủy xác nhận công trước settlement. Xác định chi phí còn lại và chứng từ vật tư nào cần được kiểm tra nhưng không tự động hủy.
4. Hủy công sau khi đã settlement 700.000, chưa có điều chỉnh quyết toán. Tính số dư lệnh trung gian.
5. Nếu giữ việc hủy công là kết quả cuối, lập cầu nối để CC-01 chỉ nhận chi phí hợp lệ.
6. Nếu thay vào đó ghi lại đủ 1,5 giờ công, giải thích vì sao không chuyển thêm 700.000 vào CC-01.
7. Sau khi mở lại TECO, reservation hiện còn nhu cầu. Cần kiểm tra điều gì trước khi xuất thêm vật tư?
8. Lập một timeline phân biệt giờ đo, giờ ghi hệ thống, giờ kiểm tra điều kiện và khoảng dừng được duyệt.
9. Liệt kê bằng chứng để kết luận lịch sử thiết bị không mất dấu hủy/ghi lại.
10. Nêu dữ kiện còn thiếu trước khi báo dừng máy thực tế.

### 12.2. Sản phẩm nộp

- Bảng cầu nối nguồn → settlement → receiver, có dấu và mốc thời gian.
- Danh sách chứng từ gốc/hủy/ghi lại với tham chiếu thật của bản thử.
- Kết quả kiểm tra khả dụng trước và sau khôi phục.
- Timeline EQ-01.
- Kết luận từng ca đạt/chưa đạt, kèm bằng chứng hoặc dữ kiện thiếu.
- Danh sách giả định cấu hình đã dùng, đặc biệt backflush và cơ chế settlement.

Không nộp chỉ một ảnh số dư bằng 0. Một khoản nguồn bị thiếu và một khoản settlement bị thiếu bằng nhau vẫn có thể làm số dư 0 nhưng nghiệp vụ sai.

## 13. Tự đối chiếu

### 13.1. Các kết quả số

| Câu | Kết quả |
|---|---|
| 1 | Nguồn 700.000; sau settlement đầy đủ CC-01 nhận 700.000 và PM-22 còn 0 |
| 2 | Thiếu 1 trong nhu cầu kế hoạch 2 trước thực hiện; chưa biết chiếc nào không dùng và trả lại ở tương lai |
| 3 | Nguồn còn 400.000; xuất 2/trả 1 nhập riêng không tự mất vì hủy công |
| 4 | 400.000 − 700.000 = −300.000 trước điều chỉnh settlement |
| 5 | Settlement ròng về 400.000; điều chỉnh ròng −300.000 so với mốc đã chuyển 700.000 |
| 6 | Nguồn về lại 700.000; nếu settlement lũy kế đã là 700.000 thì không có cơ sở chuyển thêm toàn bộ lần nữa |

Nếu đã điều chỉnh settlement ở giữa rồi mới ghi lại công, phải dựng đủ các mốc. Ví dụ theo mô hình chênh lệch:

~~~text
Nguồn:               700.000 → 400.000 → 700.000
Settlement lũy kế:    700.000 → 400.000 → 700.000
Điều chỉnh các lượt:             -300.000  +300.000
CC-01 nhận cuối:      700.000 đồng
~~~

Không cộng trị tuyệt đối của mọi dòng để báo chi phí cuối. Cặp hủy và ghi lại tồn tại để bảo toàn dấu vết nhưng phải được tính ròng theo đúng phạm vi.

### 13.2. Các kết luận nghiệp vụ

- Nhu cầu còn mở sau mở lại phải được đọc cùng số xuất, số trả, cờ hoàn tất và phê duyệt nhu cầu mới. Không tự coi nó là lệnh xuất bổ sung.
- Timeline phải cho thấy số đo 2.001 chỉ được nhập lúc 08:00 ngày 22/06; lần kiểm tra 08:15 mới thấy thông tin mới.
- Dữ liệu gốc/hủy/ghi lại và lịch sử trạng thái phải truy được; không đếm dòng lịch sử để suy số lần sửa chữa.
- Chưa có thời điểm dừng máy thực tế, nên không báo một hoặc một rưỡi giờ downtime thực tế.
- Không đóng nghiệp vụ chỉ vì đã TECO hoặc vừa chạy settlement; phải kiểm tra điều kiện tài chính và hồ sơ còn mở theo cấu hình.

## 14. Checklist kết thúc

- [ ] Mỗi nhánh có điểm khôi phục riêng và chỉ dùng dữ liệu được phép.
- [ ] Thiếu vật tư tính theo nhu cầu tại thời điểm thử, không theo lượng tiêu hao cuối.
- [ ] Xác định rõ vật tư nhập riêng hay backflush.
- [ ] Xác nhận công có liên kết gốc/hủy/ghi lại và giờ ròng đúng.
- [ ] Không hủy vật tư lần hai hoặc tạo chi phí dịch vụ lần hai.
- [ ] Trước/sau settlement có cầu nối số tiền có dấu và đúng receiver CC-01.
- [ ] Số dư 0 được giải thích bằng nguồn hợp lệ, không bằng bút toán ép cân.
- [ ] Hủy TECO không bị hiểu nhầm là xóa chứng từ hoặc xóa lịch sử.
- [ ] Thông báo BT-22 và trạng thái lệnh được kiểm tra riêng.
- [ ] Giờ đo, giờ nhập, giờ kiểm tra điều kiện và kế hoạch dừng không bị trộn.
- [ ] Kết quả cuối khớp lịch sử EQ-01 tại FL-01 và không cộng chi phí sản xuất độc lập.
- [ ] Chỉ kết luận những gì bằng chứng của bản thử thực sự chứng minh.

Điểm cốt lõi: kiểm chứng ngoại lệ bảo trì là kiểm chứng chuỗi thay đổi có thể giải thích được. Trạng thái, lượng, chi phí, settlement và lịch sử thiết bị phải cùng kể một câu chuyện, nhưng không được dùng trường của lớp này để thay bằng chứng còn thiếu của lớp khác.
