# Nghiệm thu hai lần nhập và một lần trả hàng bằng số lượng theo vị trí, kiện và chứng từ ERP

## 1. Mục tiêu của lần nghiệm thu

Một báo cáo cuối ngày ghi “còn 30 chiếc” chưa đủ chứng minh quy trình kho đúng. Cùng tổng 30 chiếc, hệ thống vẫn có thể để hàng sai vị trí, gộp hàng khách trả vào kiện ban đầu, bỏ sót thông điệp xuất kho hoặc tạo hai chứng từ cho một lần quét.

Bài học này thuộc phạm vi SAP Functional và chương Quản lý kho SAP EWM. Người học cần kết nối nghiệp vụ nhận hàng, cất hàng, lấy hàng, xuất hàng và nhận hàng khách trả với bằng chứng ở EWM và ERP, thay vì chỉ đối chiếu tổng tồn.

Sau bài học, người học có thể:

- Lập đường đi chứng từ cho hai đợt nhập của một đơn mua và một lần khách trả.
- Nghiệm thu số lượng theo sản phẩm, lô, vị trí và handling unit.
- Phân biệt việc xác nhận lấy hàng với việc ghi nhận xuất kho.
- Đối chiếu tồn EWM với ERP ở cùng phạm vi và cùng thời điểm đã xử lý thông điệp.
- Kiểm tra yêu cầu chống ghi trùng bằng tác động nghiệp vụ, không chỉ bằng thông báo thành công.
- Kết luận đạt hoặc chưa đạt trên một bộ bằng chứng có thể kiểm tra lại.

Đây là bài thiết kế và thực hành trên dữ liệu giả lập. Các bước dưới đây không phải bằng chứng rằng một hệ thống SAP thực tế đã được chạy thử. Giao diện, loại chứng từ, mã trạng thái và cách tích hợp cần được xác nhận trên đúng phiên bản của môi trường học.

## 2. Đề bài thực hành: phần người học tự giải

### 2.1. Phạm vi cố định

Dùng nhánh thương mại TM-08 của công ty TM01, kho nghiệp vụ K01, tháng 06/2026, giờ Việt Nam:

- Sản phẩm HH-08, đơn vị chiếc, lô L8.
- Tồn đầu bằng 0, không có giao dịch khác ngoài các giao dịch nêu trong ca chính.
- Mua 100 chiếc từ NCC-08 theo PO-08.
- Hàng mua đều đạt. Năm chiếc khách trả cũng đủ điều kiện bán.
- Hàng trả phải nằm trong kiện mới, không được nhập lẫn vào kiện đang chứa hàng mua còn lại.
- Các lần lấy, xuất và trả trong đề là những lần nghiệp vụ riêng. Một thông điệp gửi lại không phải là một nghiệp vụ mới.

K01 là mã kho trong bộ dữ liệu, không mặc nhiên là warehouse number, plant hay storage location của SAP. Trước khi chạy thử, người phụ trách phải ghi ánh xạ K01 sang đúng cấu hình tổ chức của môi trường.

### 2.2. Nhật ký đầu vào

| Ngày | Tham chiếu nghiệp vụ | Nội dung phải mô phỏng |
|---|---|---|
| 02/06 | PO-08 | Đặt mua 100 chiếc HH-08. |
| 04/06 | GR-81 | Nhận 60 chiếc lô L8, đóng trong HU-81, cất tại A01. |
| 05/06 | HOLD-08 | Chặn mua mới do đề nghị đổi tài khoản nhà cung cấp; PO-08 còn 40 chiếc chưa nhận. |
| 07/06 | GR-82 | Sau phê duyệt tiếp tục đơn cũ, nhận nốt 40 chiếc lô L8 vào HU-82 tại A02. Không mở quyền đặt mua mới. |
| 09/06 | SO-08 | Bán 75 chiếc cho KH-08. |
| 10/06 | DL-81 | Lấy và giao 50 chiếc từ A01. |
| 11/06 | DL-82 | Lấy và giao 25 chiếc từ A02. Máy quét gửi lại xác nhận của cùng tác vụ lấy 25 chiếc. |
| 12/06, 07:30 | DL-82 đến ERP | Phiếu xuất thực ngày 11/06 tới ERP sau 23 giờ. Đối chiếu bằng tham chiếu DL-82. |
| 12/06, 08:00 | AR-08 | Lập một hóa đơn cho hai lần giao, tổng tiền hàng 12.000.000 đồng. |
| 12/06, 10:00 | RT-08 | Khách trả 5 chiếc lô L8 từ DL-82; nhận vào HU-RT08 tại A02. |
| Sau RT-08 | RT-08 gửi lại | Gửi lại yêu cầu cùng mã. Không tạo thêm kiện, lần nhập hoặc phiếu giảm thứ hai. |

Thông tin thời gian bổ sung để đối chiếu độ trễ của DL-82:

- Xuất kho thực tế: 11/06 lúc 08:30.
- ERP nhận phiếu: 12/06 lúc 07:30.
- Khách nhận: 11/06 lúc 11:20.
- Giờ hẹn đã được khách duyệt: 11/06 lúc 11:00.

Độ trễ phiếu xuất, độ trễ giao hàng và thời điểm lập hóa đơn là ba đại lượng khác nhau. Không thay ngày xuất thực tế bằng ngày ERP nhận phiếu.

### 2.3. Sản phẩm người học phải nộp

1. Bảng tồn tại từng mốc đã hoàn tất ghi nhận nghiệp vụ.
2. Bảng tồn cuối theo vị trí và kiện, có sản phẩm và lô.
3. Ma trận tham chiếu nối mã trong đề với số chứng từ SAP thực tế.
4. Bằng chứng xử lý lần gửi lại của tác vụ DL-82 và yêu cầu RT-08.
5. Biên bản đối chiếu ERP/EWM trước và sau xử lý thông điệp đến muộn.
6. Kết luận nghiệm thu với các điều kiện đạt, điều kiện chưa đạt và vấn đề còn mở.

Hãy tự hoàn thành các bảng trước khi xem phần tự đối chiếu ở mục 8. Không dùng kết quả tổng đúng để bỏ qua kiểm tra vị trí hoặc lịch sử chứng từ.

## 3. Hiểu đúng các lớp số liệu trước khi kiểm tra

### 3.1. Đơn mua, giao nhận và tác vụ kho không cùng một đối tượng

PO-08 mô tả nghĩa vụ mua 100 chiếc. Hai đợt nhận 60 và 40 phải được truy về cùng đơn mua, nhưng mỗi đợt cần bằng chứng nhận hàng riêng. Không lấy số lượng đặt mua làm bằng chứng rằng kho đã nhận đủ.

Trong quy trình dựa trên delivery, người học cần lần theo tham chiếu từ ERP đến đối tượng nhận hàng của EWM, rồi tới các warehouse task phục vụ cất hàng. SAP mô tả warehouse request là cơ sở của các hoạt động kho; xác nhận task ghi nhận việc thực hiện chuyển hàng tới đích. Thời điểm goods receipt và hoàn tất putaway không nhất thiết trùng nhau. Xem [SAP Learning: Processing Goods Receipt](https://learning.sap.com/courses/processes-in-sap-s-4hana-ewm/processing-goods-receipt).

Trong biên bản, tách tối thiểu ba câu hỏi:

- Đã có chứng từ yêu cầu nhận đúng đợt chưa?
- Đã ghi nhận nhận hàng với đúng lượng chưa?
- Hàng đã thực sự được xác nhận tới vị trí đích chưa?

Một delivery đã tồn tại không có nghĩa là 60 chiếc đã ở A01. Một task đã được tạo cũng chưa đủ thay thế bằng chứng đã xác nhận.

### 3.2. Vị trí, kiện và lô trả lời các câu hỏi khác nhau

| Thuộc tính | Câu hỏi cần trả lời trong TM-08 |
|---|---|
| HH-08 | Đây có đúng sản phẩm cần kiểm tra không? |
| L8 | Hàng thuộc đúng lô của hai lần nhập và lần trả không? |
| A01, A02 | Hàng đang ở vị trí nào trong kho? |
| HU-81, HU-82, HU-RT08 | Hàng đang nằm trong kiện nào và có giữ riêng hàng trả không? |
| Loại tồn, chủ sở hữu, bên có quyền định đoạt | Các dòng tồn có thuộc cùng phạm vi được đối chiếu không? |
| Đơn vị chiếc | Các lượng đã được quy về cùng đơn vị chưa? |

HU là handling unit, một đơn vị đóng gói được quản lý bằng mã định danh. Không hiểu “một HU” thành “một chiếc hàng”. HU-82 ban đầu chứa 40 chiếc, nhưng sau lần giao 25 chiếc chỉ còn 15 chiếc theo ca chính.

Một mã HU có thể xuất hiện trong nhiều dòng chi tiết tồn nếu hàng được phân tách theo các thuộc tính khác. Vì vậy, đếm dòng báo cáo không phải cách đếm kiện. Cần cộng đúng lượng trong từng HU sau khi giữ đủ các chiều phân loại, đồng thời kiểm tra mã kiện có thực sự khác nhau.

### 3.3. Lấy hàng không đồng nghĩa với xuất khỏi toàn bộ kho

Khi xác nhận lấy hàng, hàng có thể rời vị trí nguồn để tới khu chờ xuất hoặc một vị trí trung gian. Nếu chưa ghi nhận goods issue, không được mặc nhiên coi số hàng này đã ra khỏi toàn bộ phạm vi tồn kho.

Trong bài này:

- Các bảng mốc cuối nghiệp vụ được lập sau khi lần xuất tương ứng đã hoàn tất.
- Nếu chụp báo cáo giữa lúc đang lấy hàng, phải tính cả hàng tại khu chờ xuất, trên tài nguyên hoặc vị trí trung gian thuộc phạm vi kiểm tra.
- Không cộng “25 đã lấy” với “25 đã xuất” thành 50 chiếc tiêu thụ.

Warehouse Management Monitor hỗ trợ theo dõi chứng từ và tồn ở nhiều vị trí, không chỉ các bin cuối. Khi kiểm tra, dùng bộ lọc và góc nhìn thích hợp cho phạm vi đã chọn; không chỉ xem hai dòng A01 và A02 rồi kết luận kho mất hàng. Tham khảo [SAP Learning: Using the Warehouse Management Monitor](https://learning.sap.com/courses/exploring-business-processes-in-sap-ewm-for-sap-s-4hana-cloud-private-edition/using-the-warehouse-management-monitor).

### 3.4. ERP không phải bản sao báo cáo bin/HU của EWM

Đối chiếu ERP/EWM phải được thực hiện ở cấp dữ liệu hai phía thực sự có chung. Một báo cáo ERP theo plant và storage location không thể dùng để xác nhận trực tiếp rằng HU-RT08 đang nằm tại A02.

Tài liệu SAP phân biệt thông điệp goods movement với thông tin HU: thông điệp goods movement không chứa dữ liệu HU; với các chuyển động liên quan delivery, hệ thống giao tiếp qua thông điệp delivery. Vì vậy cần kiểm tra đúng luồng tích hợp của cấu hình, không giả định mọi thông điệp đều mang đủ chi tiết kiện. Xem [SAP Help: Communication of Goods Movements from EWM to SAP ERP](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/ce32eae1b3db423fb4625f3d692cae6f/9df36e12019b499fa616a2314edf0c1a.html).

Quy tắc nghiệm thu của bài là:

- EWM chứng minh tồn theo bin và HU.
- Chứng từ tích hợp chứng minh đường đi và tác động của từng sự kiện.
- ERP chứng minh lượng hàng ở cấp tổ chức và loại tồn tương ứng.
- Bảng ánh xạ nối các lớp đó lại, không ép ERP có một bảng chi tiết giống EWM.

## 4. Chuẩn bị bộ bằng chứng trước khi chạy

### 4.1. Chốt phạm vi tổ chức và trạng thái tồn

Điền các giá trị sau theo môi trường học, không tự đặt mã SAP còn thiếu:

| Trường cấu hình | Giá trị cần ghi nhận |
|---|---|
| Kiểu triển khai | Embedded hoặc decentralized; phiên bản được dùng |
| Kho nghiệp vụ | K01 của TM01 |
| Kho EWM | Warehouse number thực tế ánh xạ K01 |
| Phạm vi ERP | Plant và storage location liên quan |
| Đơn vị đối chiếu | Chiếc và mã đơn vị tương ứng trong hệ thống |
| Sản phẩm, lô | Ánh xạ HH-08 và L8 |
| Trạng thái tồn | Loại tồn đầu vào, đang cất hàng và đủ điều kiện bán |
| Giới hạn thời gian | Mốc nghiệp vụ và mốc trích xuất báo cáo |
| Người thực hiện | Người nhận, người xác nhận kho, người kiểm tra |

Nếu cấu hình dùng nhiều storage location để thể hiện các trạng thái nhận/cất hàng, phải nêu rõ cách tổng hợp. Không bỏ sót một storage location rồi diễn giải phần chênh lệch là hàng mất.

### 4.2. Không dùng mã tình huống thay cho số chứng từ SAP

GR-81, GR-82, DL-81 và RT-08 là mã tham chiếu trong đề. Hệ thống có thể sinh số khác. Người học phải ghi số thực tế và dòng chứng từ, không chỉ chụp một ảnh có dòng chữ “GR-81”.

Mẫu sổ liên kết:

| Tham chiếu đề | Đối tượng ERP cần nối | Đối tượng EWM cần nối | Bằng chứng tác động |
|---|---|---|---|
| GR-81 | Dòng PO-08, đối tượng nhận và chứng từ nhập liên quan | Inbound, task cất hàng, HU-81 | 60 chiếc L8 tại A01 |
| GR-82 | Cùng dòng PO-08, lần nhận thứ hai | Inbound, task cất hàng, HU-82 | 40 chiếc L8 tại A02 trước xuất |
| DL-81 | Giao hàng và chứng từ xuất tương ứng | Outbound, task lấy hàng | Xuất 50 chiếc từ A01 |
| DL-82 | Giao hàng và chứng từ xuất tương ứng | Outbound, task lấy hàng | Xuất 25 chiếc từ A02, không ghi trùng |
| RT-08 | Luồng trả hàng, chứng từ nhập trả tương ứng | Inbound trả hàng, task, HU-RT08 | Nhận lại 5 chiếc tại A02 |
| CM-08 | Chứng từ giảm phải thu nối RT-08 | Tham chiếu truy xuất nếu cấu hình có | Không thay thế chứng từ nhập hàng |

Nếu một nghiệp vụ có nhiều task do cấu hình, ghi tất cả task và tổng lượng liên quan. Không áp đặt mỗi nghiệp vụ phải đúng một task hoặc một mã số trên cả hai hệ thống.

### 4.3. Quy tắc lưu ảnh và báo cáo

Mỗi bằng chứng phải cho biết:

1. Thời gian chụp, múi giờ và thời điểm nghiệp vụ được chọn.
2. Hệ thống, kho, bộ lọc sản phẩm/lô và loại tồn.
3. Mã chứng từ hoặc đối tượng đủ để truy lại.
4. Số lượng, đơn vị và trạng thái có liên quan.
5. Có bao gồm task chưa hoàn tất, vị trí trung gian hay thông điệp chưa xử lý hay không.

Đặt nhãn bằng chứng như “TM08-GR81-sau-putaway” để dễ tìm. Đây là nhãn hồ sơ kiểm thử, không phải yêu cầu đổi số chứng từ SAP.

## 5. Trình tự nghiệm thu ca chính

### 5.1. Kiểm tra hai lần nhập và phần mua còn mở

**Sau GR-81**

- Truy PO-08 tới lần nhận 60 chiếc.
- Xác nhận hàng đúng HH-08, L8 và đơn vị chiếc.
- Truy HU-81 và task cất hàng tới A01.
- Kiểm tra lượng đã nhận so với phần đơn còn mở.
- Đối chiếu bằng chứng nhập tại ERP theo phạm vi đã cấu hình.

**Tại HOLD-08**

Đơn mua cũ vẫn còn 40 chiếc chưa nhận. Theo dữ liệu bài, việc chặn mua mới không được tự xóa phần còn mở hoặc đảo lần nhận 60 chiếc.

Kiểm tra có bằng chứng phê duyệt tiếp tục PO-08 trước GR-82. Không suy ra rằng chấp nhận lần nhận cuối đồng nghĩa nhà cung cấp được mở lại quyền đặt mua mới. Nội dung thanh toán và xác minh ngân hàng là nhánh kiểm soát riêng; bài này chỉ lưu tham chiếu phê duyệt cần thiết cho lần nhận.

**Sau GR-82**

- Gắn lần nhận 40 chiếc với đúng PO-08, không tạo thành một đơn mua khác.
- Truy HU-82 và A02.
- Đối chiếu hai lần nhận cộng đủ 100 chiếc.
- Xác nhận phần chưa nhận của số lượng đặt mua về 0 theo ca chính.
- Giữ riêng hai kiện ban đầu; không biến hai lần nhận thành hai bản sao toàn bộ PO.

### 5.2. Kiểm tra các lần giao trước khi nhận lại

Phải xử lý DL-81 và DL-82 trước khi đánh giá RT-08. Nếu bỏ qua hai lần xuất, phép cộng hai lần nhập và lần trả sẽ cho một con số không phản ánh tồn thật.

Với từng delivery:

1. Truy nguồn lấy hàng tới bin và HU có liên quan.
2. Phân biệt lượng yêu cầu, lượng task xác nhận và lượng đã goods issue.
3. Kiểm tra lô L8, tham chiếu khách hàng và lần giao.
4. Ghi số chứng từ xuất và trạng thái tích hợp tương ứng.
5. Chụp tồn sau khi lần xuất hoàn tất, không lấy ảnh giữa công đoạn làm ảnh cuối.

Riêng DL-82, lưu thêm mã task và yêu cầu máy quét gốc. Dùng chính yêu cầu đó cho phép thử gửi lại; không tạo một task mới rồi gọi đó là “gửi lại”.

### 5.3. Kiểm tra lần khách trả RT-08

RT-08 trả 5 chiếc từ DL-82, không phải nhập thêm từ nhà cung cấp.

Kiểm tra đủ chuỗi:

- Yêu cầu trả chỉ ra DL-82 và đúng dòng HH-08.
- Hàng thực nhận đúng lô L8 và lượng 5 chiếc.
- Hồ sơ xác nhận hàng đủ điều kiện bán theo giả định của đề.
- Kiện hàng trả mang mã HU-RT08 riêng.
- Task cất hàng trả hoàn tất tại A02.
- Chứng từ nhập trả và tác động tồn đã được ghi nhận đúng một lần.

SAP hỗ trợ quy trình hàng trả với đối tượng nhận hàng và xử lý ở cấp bin; các bước kiểm tra và quyết định xử lý phụ thuộc biến thể returns/QM được triển khai. Không tự cho rằng mọi hệ thống đều dùng cùng một luồng kiểm tra. Xem [SAP Help: Advanced Returns Management](https://help.sap.com/saphelp_ewm700_ehp02/helpdata/en/57/0d7a28ff3e465d9780b3afcf1cab78/content.htm?no_cache=true).

Trong TM-08, “đủ điều kiện bán” là kết quả cuối cần đạt theo đề. Nếu môi trường đưa hàng trả qua khu kiểm tra, phải lưu bằng chứng quyết định và chuyển trạng thái trước khi kết luận 5 chiếc đã khả dụng. Việc tạo phiếu giảm CM-08 không tự chứng minh hàng đã vào bin hoặc đã được giải phóng.

## 6. Gửi lại thông điệp: kiểm tra tác động, không chỉ mã phản hồi

### 6.1. Xác nhận task lấy 25 chiếc của DL-82

Đây là yêu cầu nghiệp vụ cần kiểm chứng, không phải lời khẳng định mọi giao diện SAP mặc định đều chống trùng theo cùng một khóa.

Thực hiện trong môi trường thử đã được phép:

1. Lưu task, dòng giao hàng, mã yêu cầu nguồn và trạng thái trước lần gửi đầu.
2. Gửi xác nhận lần đầu, lưu phản hồi và tác động lượng.
3. Gửi lại cùng định danh nghiệp vụ của yêu cầu đó.
4. Kiểm tra task không tạo thêm một lần lấy 25 chiếc.
5. Kiểm tra chứng từ xuất và tổng tồn không chịu thêm một lần giảm do thông điệp lặp.
6. Lưu cách giao diện đã xử lý: trả trạng thái đã hoàn tất, từ chối yêu cầu trùng hoặc kết quả tương đương.

Một phản hồi lỗi ở lần gửi lại vẫn có thể là kết quả đúng nếu hệ thống không làm thay đổi nghiệp vụ lần thứ hai và thông báo đủ để xử lý. Ngược lại, HTTP thành công hoặc đèn xanh không đủ nếu tồn đã bị trừ tiếp.

Nếu giao diện không có khóa thông điệp bên ngoài, xác định cơ chế dùng trạng thái task, tham chiếu giao hàng hoặc kiểm soát tích hợp tương ứng. Không tự gán tên trường kỹ thuật chưa kiểm tra.

### 6.2. Gửi lại RT-08

Lưu trạng thái ngay sau khi lần trả đầu tiên hoàn tất, rồi gửi lại đúng yêu cầu RT-08:

- Không có thêm 5 chiếc.
- Không có một HU hàng trả chứa thêm 5 chiếc do cùng yêu cầu.
- Không có chứng từ nhập trả thứ hai mang cùng tác động.
- Không có phiếu giảm thứ hai làm giảm thêm phải thu.

Phạm vi chứng minh không dừng ở kiểm tra số mã RT-08 trong màn hình. Hai bản ghi tích hợp có thể cùng tham chiếu một nghiệp vụ nhưng chỉ một bản được ghi nhận; ngược lại, hai chứng từ nghiệp vụ khác số có thể đã ghi trùng. Phải truy tác động và liên kết.

Nếu cần xử lý lỗi thử, dùng quy trình hủy/đảo hoặc tái xử lý đã được phê duyệt trong môi trường thử. Không sửa trực tiếp bảng tồn hoặc đổi mã RT-08 để vượt cơ chế kiểm soát.

## 7. Đối chiếu với ERP khi phiếu DL-82 đến muộn

### 7.1. Lập hai trục thời gian

| Trục | Câu hỏi |
|---|---|
| Thời gian nghiệp vụ | Hàng thực xuất khi nào? |
| Thời gian hệ thống | Phiếu đến, được xử lý và được ghi nhận tại ERP khi nào? |

Theo đề, DL-82 thực xuất 11/06 lúc 08:30 và tới ERP 12/06 lúc 07:30. Chênh lệch hai mốc là 23 giờ. Không thay bằng thời gian khách nhận hoặc thời gian lập AR-08.

“ERP đã nhận” cũng chưa tự chứng minh “ERP đã xử lý thành công”. Nếu có lỗi hàng đợi, khóa hoặc lỗi chứng từ, phải ghi tình trạng còn mở và kiểm tra bằng chứng ghi nhận cuối.

### 7.2. Bảng giải thích chênh lệch đang chờ

Khi hai hệ thống chưa ở cùng trạng thái xử lý, sử dụng cầu nối chênh lệch:

> Tồn ERP ở mốc chọn + tác động các nghiệp vụ kho đã xảy ra nhưng ERP chưa ghi nhận = tồn EWM ở cùng phạm vi.

Ví dụ có điều kiện: giả sử DL-81 đã được ERP ghi nhận, DL-82 chưa tới và chưa có RT-08. Khi ấy chênh lệch giữa hai phía phải được giải thích bằng đúng 25 chiếc đã xuất ở DL-82, không phải bằng một chứng từ kiểm kê mới.

Ghi từng sự kiện chờ với mã tham chiếu, dấu tác động và trạng thái xử lý. Không chỉ ghi “lệch do đồng bộ” mà không chỉ ra được delivery và số lượng.

Sau khi DL-82 được xử lý thành công, chụp lại hai phía trước lần trả nếu môi trường cho phép. Sau khi RT-08 được ghi nhận, lập một lần đối chiếu cuối khác. Không ghép ảnh ERP trước DL-82 với ảnh EWM sau RT-08 rồi gọi phần chênh lệch đó là lỗi cuối kỳ.

### 7.3. Không dùng công cụ đối chiếu để che lỗi chứng từ

Tài liệu SAP lưu ý giao dịch Stock Comparison ERP không tự ghi chuyển động hàng hóa trong EWM. Vì thế, một báo cáo so tồn không thay thế việc xử lý nguyên nhân gây lệch và kiểm tra đường đi chứng từ. Tham khảo [SAP Help: Communication of Goods Movements from EWM to SAP ERP](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/ce32eae1b3db423fb4625f3d692cae6f/9df36e12019b499fa616a2314edf0c1a.html).

Khi phát hiện lệch:

1. Giữ ảnh hiện trạng và bộ lọc.
2. Kiểm tra nghiệp vụ chờ, chứng từ lỗi và mốc xử lý.
3. Xác định hàng có thực sự thiếu hay chỉ thiếu ghi nhận ở một phía.
4. Chọn phương án xử lý đúng thẩm quyền.
5. Đối chiếu lại sau xử lý, kèm tham chiếu nguyên nhân.

Không tạo nhập bù 25 chiếc chỉ để cân bằng một phía khi DL-82 vẫn còn chờ.

## 8. Phần tự đối chiếu: kết quả và cách lập luận

### 8.1. Bảng tồn sau từng nghiệp vụ đã hoàn tất

Bảng này giả định mỗi mốc đã hoàn tất nhận/cất hoặc xuất tương ứng; không có hàng còn trên task trung gian ở mốc chụp.

| Mốc | HU-81 tại A01 | HU-82 tại A02 | HU-RT08 tại A02 | Tổng chiếc trong kho |
|---|---:|---:|---:|---:|
| Đầu kỳ | 0 | 0 | 0 | 0 |
| Sau GR-81 | 60 | 0 | 0 | 60 |
| Sau GR-82 | 60 | 40 | 0 | 100 |
| Sau DL-81 | 10 | 40 | 0 | 50 |
| Sau DL-82 | 10 | 15 | 0 | 25 |
| Sau RT-08 | 10 | 15 | 5 | 30 |
| Sau gửi lại RT-08, không có nghiệp vụ mới | 10 | 15 | 5 | 30 |

Lần quét lại task DL-82 không tạo một dòng nghiệp vụ tiêu thụ mới trong bảng. Ở mốc đã xuất xong DL-82, tổng vẫn là 25 chiếc trước khi khách trả.

### 8.2. Ba phép đối chiếu độc lập

**Theo luồng nhập/xuất**

- Nhập nhà cung cấp: 60 + 40 = 100 chiếc.
- Xuất khách: 50 + 25 = 75 chiếc.
- Nhập trả: 5 chiếc.
- Tồn cuối: 0 + 100 − 75 + 5 = 30 chiếc.
- Lượng giao thuần sau trả: 75 − 5 = 70 chiếc.

**Theo vị trí**

- A01: 60 − 50 = 10 chiếc.
- A02: 40 − 25 + 5 = 20 chiếc.
- Tổng hai vị trí: 10 + 20 = 30 chiếc.

**Theo kiện chứa hàng cuối ca**

| Sản phẩm | Lô | Vị trí | HU | Lượng cuối | Nguồn và diễn giải |
|---|---|---|---|---:|---|
| HH-08 | L8 | A01 | HU-81 | 10 | Phần còn lại từ GR-81 sau DL-81 |
| HH-08 | L8 | A02 | HU-82 | 15 | Phần còn lại từ GR-82 sau DL-82 |
| HH-08 | L8 | A02 | HU-RT08 | 5 | Hàng khách trả theo RT-08 |
| **Tổng** | | | | **30** | Ba HU đang chứa hàng thuộc phạm vi cuối ca |

Ba HU trong bảng là ba kiện còn chứa lượng của ca chính. Không có nghĩa là hệ thống chỉ được còn đúng ba bản ghi HU trong toàn bộ lịch sử; kiện rỗng, kiện giao đi hoặc đối tượng đóng gói khác có thể vẫn được lưu.

Nếu báo cáo cuối hiện HU-82 có 20 và không có HU-RT08 chứa hàng, tổng kho vẫn đúng nhưng không đạt điều kiện giữ riêng hàng trả.

### 8.3. Tồn ERP phải khớp cái gì?

Sau khi mọi ghi nhận của ca chính đã thành công, ERP và EWM phải giải thích được cùng tồn cuối 30 chiếc HH-08, L8 ở phạm vi tổ chức/loại tồn đã ánh xạ.

ERP không bắt buộc có các dòng A01 = 10 và A02 = 20 như EWM. Bằng chứng ERP cần nối được:

- Hai lần nhập nhà cung cấp, tổng 100 chiếc.
- Hai lần xuất khách, tổng 75 chiếc.
- Một lần nhập trả, 5 chiếc.
- Tồn cuối 30 chiếc, không còn tác động chờ chưa giải thích.

Nếu cấu hình chia loại tồn hoặc storage location, tổng hợp đúng phạm vi đã chốt trước khi so. Trường hợp 5 chiếc vẫn ở loại tồn chờ kiểm, tổng vật lý có thể là 30 nhưng điều kiện toàn bộ hàng đủ bán chưa đạt.

### 8.4. Hai phép thử gửi lại phải cho kết quả gì?

| Phép thử | Lượng thay đổi thêm do bản gửi lại | Kết quả cuối cần giữ |
|---|---:|---|
| Gửi lại xác nhận cùng task DL-82 | 0 chiếc | Không có lần lấy hoặc xuất thứ hai cho cùng sự kiện |
| Gửi lại RT-08 | 0 chiếc | Một lần nhập trả 5, HU-RT08 chứa 5, không có phiếu giảm trùng |

Đối chiếu phụ về tiền chỉ dùng để phát hiện chứng từ trả trùng: theo đề, CM-08 giảm 5 × 160.000 = 800.000 đồng. Không dùng giá trị tiền này để chứng minh số lượng tại A02; bằng chứng kho vẫn phải có lượng, lô, kiện và chứng từ nhập trả.

### 8.5. Dấu hiệu lỗi có thể chẩn đoán từ số lượng

Các dòng dưới đây là phép suy luận trên bản sao thử có đúng một lỗi được nêu; không phải bằng chứng khẳng định nguyên nhân duy nhất trong hệ thống thực.

| Hiện tượng | Giả thuyết cần kiểm tra | Phép kiểm tra tiếp |
|---|---|---|
| Cuối ca 35 thay vì 30 | RT-08 bị ghi nhận thêm 5 | Truy chứng từ nhập trả, mã nguồn và HU phát sinh |
| Cuối ca 5 thay vì 30 | DL-82 bị giảm tồn thêm 25 | Truy task lặp, goods issue và lịch sử tác động |
| Cuối ca 70 thay vì 30 | GR-82 bị ghi thêm 40 | Truy các lần nhận gắn PO-08 |
| Tổng 30, HU-82 có 20 | Hàng trả bị nhập lẫn vào kiện cũ | Truy HU-RT08 và task đích |
| Tổng 30, A01 có 15 và A02 có 15 | Sai vị trí hoặc sai nguồn lấy/trả | Truy chuyển vị trí và nguồn/đích của task |
| ERP còn cao hơn EWM 25 trước khi xử lý DL-82 | Có thể là độ trễ đã biết của DL-82 | Kiểm tra đúng mốc, delivery và trạng thái xử lý |

Không tự điều chỉnh tồn chỉ dựa vào việc số lệch trùng một lượng trong bảng. Một hệ thống thực có thể đồng thời có nhiều lỗi hoặc có bộ lọc sai.

## 9. Các nhánh kiểm tra độc lập, không cộng vào ca chính

Khôi phục đúng trạng thái đầu vào của từng nhánh. Không giữ các thay đổi của nhánh trước để chạy nhánh sau.

### 9.1. Tách trạng thái trong HU-82 trước xuất

Tại mốc HU-82 đang có 40 chiếc sau GR-82, tạo bản sao thử với 35 chiếc đạt và 5 chiếc chờ kiểm theo đề.

Yêu cầu:

- Tổng vật lý của HU-82 vẫn là 40.
- Phần đủ điều kiện lấy hàng phản ánh đúng 35 theo giả định nhánh.
- Báo cáo phải phân biệt loại tồn; không gọi 5 chờ kiểm là 5 đã mất.
- Không đem kết quả này thay thế ca chính, vốn giả định toàn bộ hàng đều đạt.

### 9.2. Chỉ lấy được 23 trên yêu cầu 25

Dùng bản sao phù hợp của DL-82:

- Ghi số thực lấy 23, phần còn mở 2.
- Không đánh dấu đủ 25 chỉ để hoàn tất màn hình.
- Lưu cách xử lý thiếu theo quy trình thử đã cấu hình.
- Nếu tiếp tục xuất 23, phải dùng kỳ vọng tồn của nhánh, không dùng bảng ca chính.

### 9.3. Khách giảm từ 25 xuống 20 trước xuất

Trong bản sao khác, 25 chiếc đã được lấy nhưng chưa xuất. Khách giảm xuống 20:

- Trả đúng 5 chiếc về A02 theo quy trình phù hợp.
- Xác nhận còn 20 ở luồng chuẩn bị xuất, không tạo thêm hàng.
- Chỉ xuất 20 theo yêu cầu mới được duyệt.
- Theo dõi các task trả và chứng từ thay đổi; không coi trả về bin là nhập mới từ khách.

### 9.4. Kiểm kê khi vẫn còn task mở

Tách nhánh kiểm kê khỏi ca chính:

- Ghi giờ chốt số liệu.
- Liệt kê task mở và vị trí trung gian tại thời điểm đếm.
- Áp dụng cơ chế kiểm soát chuyển động phù hợp với thiết kế kiểm kê của môi trường.
- Hoàn tất đối chiếu trước khi duyệt chênh lệch.
- Không suy thiếu hàng chỉ vì bin nguồn giảm nhưng hàng đang ở vị trí khác trong kho.

Mục tiêu là nhận biết phạm vi của ảnh chụp dữ liệu, không phải tự chọn một quy tắc khóa kiểm kê cho mọi hệ thống EWM.

## 10. Mẫu biên bản nghiệm thu ngắn

### 10.1. Điều kiện đạt bắt buộc

| Mã | Điều kiện | Bằng chứng cần có |
|---|---|---|
| AC-01 | Hai lần nhận đúng PO-08, tổng 100; không còn lượng chưa nhận của ca chính | Tham chiếu đơn mua và hai lần nhập |
| AC-02 | Sau putaway, 60 ở A01/HU-81 và 40 ở A02/HU-82 trước xuất | Task và ảnh tồn có bộ lọc |
| AC-03 | Hai lần xuất tổng 75, đúng nguồn lấy | Outbound, task và chứng từ xuất |
| AC-04 | RT-08 nhập đúng 5 từ DL-82 vào HU-RT08 tại A02 | Luồng trả, task, trạng thái hàng |
| AC-05 | Tồn cuối A01 = 10; A02 = 20; ba kiện chứa 10/15/5 | Báo cáo bin/HU cuối ca |
| AC-06 | Gửi lại task DL-82 và RT-08 không thêm tác động | Log nguồn, phản hồi, chứng từ và số trước/sau |
| AC-07 | ERP/EWM khớp 30 sau xử lý đủ các nghiệp vụ | Cầu nối chênh lệch và báo cáo hai phía |
| AC-08 | Phiếu DL-82 giữ ngày xuất thực và được truy đúng một lần | Dấu thời gian, tham chiếu và kết quả xử lý |
| AC-09 | Không còn lỗi tích hợp chưa giải thích ảnh hưởng ca chính | Danh sách ngoại lệ và trạng thái xử lý |

### 10.2. Cách viết kết luận

**Mẫu khi đạt**

> Ca TM-08 đạt các điều kiện AC-01 đến AC-09 trên môi trường thử đã ghi trong hồ sơ. Tồn cuối 30 chiếc HH-08 lô L8, gồm A01/HU-81: 10; A02/HU-82: 15; A02/HU-RT08: 5. Các nghiệp vụ ERP/EWM đã được đối chiếu theo cùng phạm vi. Hai phép gửi lại không tạo tác động thêm. Bằng chứng và số chứng từ được liệt kê trong sổ liên kết.

Chỉ sử dụng mẫu này khi thực sự có đầy đủ bằng chứng chạy thử.

**Mẫu khi chưa đạt**

> Chưa nghiệm thu. Tồn tổng 30 chiếc đã khớp nhưng chưa chứng minh được 5 chiếc RT-08 nằm riêng trong HU-RT08. AC-04 và AC-05 còn mở. Cần truy task cất hàng trả, chụp chi tiết HU và kiểm tra lại trước khi ký.

Kết luận “đạt có điều kiện” không được dùng để bỏ qua chứng từ ghi trùng hoặc lượng chưa giải thích. Nếu mới đọc tài liệu và tính bảng kỳ vọng, kết luận đúng là “đã chuẩn bị kịch bản và kết quả đối chiếu mẫu”, chưa phải “SAP đã nghiệm thu thành công”.

## 11. Những lỗi tư duy cần tránh

- **Cộng 60 + 40 + 5 rồi kết luận tồn 105:** đã bỏ qua hai lần xuất 75.
- **Trừ lượng lấy và lượng xuất hai lần:** nhầm hai trạng thái của cùng luồng với hai nghiệp vụ tiêu thụ.
- **Chỉ so tổng 30:** bỏ lọt lỗi sai bin, sai HU hoặc hàng còn chờ kiểm.
- **Cộng dòng HU cùng với dòng tổng bin:** cùng lượng bị đếm hai lần khi ghép báo cáo.
- **Dùng số dòng thay số kiện:** một HU có thể có nhiều dòng phân loại tồn.
- **Coi CM-08 là chứng từ nhập kho:** giảm công nợ không chứng minh hàng đã cất.
- **Dùng ngày 12/06 cho mọi dấu thời gian DL-82:** mất bằng chứng xuất ngày 11/06 và độ trễ 23 giờ.
- **Gửi lại bằng một mã nghiệp vụ mới:** không còn là phép thử chống trùng của cùng yêu cầu.
- **Lấy ảnh ERP và EWM ở hai mốc khác nhau:** tạo chênh lệch giả.
- **Nhập bù để cân tồn khi còn delivery chờ:** có thể làm trùng tồn khi thông điệp gốc được xử lý.

## 12. Tự kiểm tra hiểu bài

1. Vì sao cuối ca A02 có 20 chiếc nhưng HU-82 chỉ có 15?
2. Tổng tồn 30 có đủ chứng minh RT-08 chỉ được ghi nhận một lần không?
3. Khi task lấy 25 đã xác nhận nhưng goods issue chưa hoàn tất, cần kiểm tra thêm khu vực nào?
4. ERP chưa nhận DL-82 thì phải dùng bằng chứng nào để giải thích chênh lệch?
5. Vì sao độ trễ ERP 23 giờ không phải độ trễ giao hàng cho khách?
6. Nếu 5 chiếc hàng trả vẫn chờ kiểm, điều kiện nào chưa đạt dù tổng vật lý vẫn bằng 30?
7. Những trường hợp nào tổng số đúng nhưng lần nghiệm thu vẫn phải kết luận chưa đạt?

Trả lời bằng tham chiếu chứng từ và phạm vi thời gian, không chỉ bằng một phép tính tổng.

## 13. Tài liệu tham khảo chính thức

Các tài liệu dưới đây làm rõ cơ chế và đối tượng SAP; các mã TM-08, số lượng và tiêu chí nghiệm thu trong bài lấy từ bộ dữ liệu thực hành, không phải ví dụ do SAP công bố.

- [SAP Learning — Processing Goods Receipt](https://learning.sap.com/courses/processes-in-sap-s-4hana-ewm/processing-goods-receipt): nhận hàng, warehouse request, task và khác biệt giữa nhận với hoàn tất cất hàng.
- [SAP Learning — Using the Warehouse Management Monitor](https://learning.sap.com/courses/exploring-business-processes-in-sap-ewm-for-sap-s-4hana-cloud-private-edition/using-the-warehouse-management-monitor): quan sát chứng từ, tồn và ngoại lệ theo phạm vi được chọn.
- [SAP Help — Communication of Goods Movements from EWM to SAP ERP](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/ce32eae1b3db423fb4625f3d692cae6f/9df36e12019b499fa616a2314edf0c1a.html): luồng thông điệp và giới hạn của đối chiếu tồn.
- [SAP Help — Advanced Returns Management](https://help.sap.com/saphelp_ewm700_ehp02/helpdata/en/57/0d7a28ff3e465d9780b3afcf1cab78/content.htm?no_cache=true): ví dụ tích hợp hàng trả và xử lý ở cấp vị trí; tài liệu thuộc phiên bản cũ, cần đối chiếu lại biến thể của môi trường hiện hành trước khi áp dụng các bước cấu hình.

Điểm cốt lõi: nghiệm thu không phải chỉ tìm được số 30, mà là chứng minh cùng 30 chiếc đó có đúng nguồn gốc, đúng vị trí, đúng kiện, đúng trạng thái và đúng chuỗi ghi nhận ở cả kho lẫn ERP.
