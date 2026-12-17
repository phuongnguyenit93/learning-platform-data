# Dựng lại một chuyến tách tải và đối chiếu phụ phí thay đổi với số tiền trên hóa đơn cước

Một phương án vận tải chỉ được nghiệm thu khi trả lời được cả hai câu hỏi: **hàng nào thực sự đi trên chuyến nào** và **từng đồng cước trên hóa đơn xuất phát từ căn cứ nào**. Tổng tiền khớp nhưng một nhu cầu bị bỏ lại, một chuyến đã hủy vẫn được tính phí, hoặc phụ phí bị lặp thì hồ sơ vẫn sai.

Bài này dùng dữ liệu giả lập TM-08 của công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam. Phạm vi là vận tải đường bộ SAP TM trong module SAP Functional: lần theo nhu cầu, delivery, phương án chia tải, freight order, kết quả tính cước và chứng từ đối chiếu hóa đơn. Không thực hiện giao dịch SAP thật hoặc thanh toán nhà vận tải.

## 1. Kết quả cần đạt và ranh giới bài thực hành

Sau bài học, người học có thể:

- Khôi phục phương án hai chuyến từ chứng từ nguồn mà không tạo thêm nhu cầu vận tải.
- Kiểm tra tải trọng từng chuyến thay vì chỉ nhìn tổng lượng của đơn bán.
- Phân biệt chia lại việc gán nhu cầu cho phương tiện với tách số lượng của chính một freight unit.
- Tính lại cước theo khối lượng thực giao, kiểm tra phạm vi áp dụng của phí cố định và phụ phí.
- Giải thích thay đổi giữa hóa đơn nhà vận tải đề nghị và giá trị được chấp nhận.
- Giữ lịch sử chứng từ khi sửa cước; không xóa dấu vết để làm tổng tiền khớp.
- Chứng minh việc xử lý lại thông điệp hoặc mở lại bảng tính không tạo thêm chuyến, thêm công nợ hoặc thêm chi phí.

Có **hai nhánh thực hành độc lập**:

| Nhánh | Mục đích | Dữ liệu |
|---|---|---|
| Ca chính | Dựng lại hai chuyến đã giao, tính cước và xử lý một phụ phí lặp | FO-81/FO-82, DL-81/DL-82, 50 kg và 25 kg |
| Ca kiểm tra quá tải | Chứng minh hai nhu cầu cùng tuyến không luôn ghép được vào một xe | Hai đơn độc lập 30 kg và 25 kg, xe 50 kg |

Khôi phục dữ liệu trước khi đổi nhánh. Không cộng 55 kg của ca quá tải vào 75 kg đã giao của ca chính. Không sử dụng cước của một nhánh làm bằng chứng thanh toán cho nhánh kia.

Trong ca chính, thuế, chiết khấu và chênh lệch tỷ giá đều bằng 0; đơn vị tiền tệ là VND. Các mức giá dưới đây là giả định học tập đã cho, không phải biểu cước mặc định của SAP hay quy tắc pháp lý về cước vận tải.

## 2. Đọc đúng quan hệ giữa nhu cầu và chuyến

### 2.1. Các đối tượng cần nhận diện

| Đối tượng | Câu hỏi cần trả lời | Bằng chứng tối thiểu |
|---|---|---|
| Đơn bán | Khách yêu cầu bán bao nhiêu? | Dòng đơn, hàng hóa, số lượng |
| Delivery | Kho thực hiện giao phần hàng nào? | Dòng delivery, số lượng xuất, ngày nghiệp vụ |
| Freight unit, gọi tắt FU | Nhu cầu vận tải được SAP biểu diễn ra sao? | FU và stage thực tế liên quan đến dòng nguồn |
| Freight order, gọi tắt FO | Nhu cầu được gán cho chuyến/công suất nào? | FO, nhu cầu đã gán, phương tiện, tải, mốc thực hiện |
| Kết quả tính cước | Dòng giá nào tính cho đơn vị nào? | Charge type, cơ sở tính, mức giá, số lần áp dụng |
| Chứng từ settlement | Cước nào đã được chuyển sang xử lý tài chính? | Chứng từ nguồn, khoản cước và trạng thái |
| Hóa đơn nhà vận tải | Nhà vận tải đang đòi thanh toán phần nào? | Số hóa đơn, dòng tham chiếu, số tiền và tình trạng kiểm tra |

SAP phân biệt nhu cầu vận tải với chứng từ đại diện công suất. Không suy ra có đúng một FU cho mỗi delivery hoặc có đúng một hóa đơn cho mỗi FO nếu chưa kiểm tra hệ thống. Cấu hình tích hợp và quy tắc tạo FU có thể làm quan hệ thực tế khác với cách chia dòng trên bảng bài tập. [SAP Learning: Defining Transportation Documents](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-transportation-management/defining-transportation-documents_d7d89319-e8ad-44b3-9eb3-b77eb576bf4e)

### 2.2. “Tách tải” không đồng nghĩa sao chép một chuyến

Trong bài này, tách tải là đưa nhu cầu vào các chuyến đủ sức chở và vẫn giữ được liên kết với nguồn. Một số trường hợp cần chỉ bỏ gán một nhu cầu khỏi FO rồi gán sang FO khác; trường hợp khác mới cần tách lượng của nhu cầu theo chức năng được hỗ trợ.

Không được:

- Sao chép FO rồi giữ nguyên toàn bộ hàng trên cả bản cũ lẫn bản mới.
- Tạo delivery thứ hai cho cùng một lượng đã xuất chỉ để có chứng từ nối với FO mới.
- Đổi tải trọng danh định của xe 50 kg thành 55 kg để bỏ qua lỗi.
- Xóa một nhu cầu chưa gán để danh sách “unplanned” trở về 0.
- Đánh dấu một FO là đã thực hiện chỉ vì kế hoạch trên màn hình đã được lưu.

Trong SAP, thao tác lập kế hoạch có thể tạo, đổi hoặc bỏ gán các stage nhu cầu với công suất. Quyền thực hiện và hiệu lực của thao tác phụ thuộc trạng thái chứng từ, planning profile và phiên bản. Bài thực hành phải ghi lại chức năng thật được dùng, không giả định một nút “Split” tồn tại giống nhau ở mọi hệ thống. [SAP Learning: Creating Transportation Plans](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-transportation-management/creating-transportation-plans_f86e8eca-4d10-406c-ac36-67d367e158ac)

## 3. Dữ liệu ca chính: dựng lại hai chuyến có thật trong bộ đề

### 3.1. Nguồn hàng và giao hàng

TM01 bán chịu 75 chiếc HH-08 cho KH-08 theo SO-08, giá bán 160.000 đồng/chiếc. Mỗi chiếc nặng 1 kg. Xe chở tối đa 50 kg.

| Tham chiếu | Nội dung |
|---|---|
| DL-81 | Giao 50 chiếc từ A01 |
| DL-82 | Giao 25 chiếc từ A02 |
| FO-81 | Chở DL-81 ngày 10/06 |
| FO-82 | Chở DL-82 ngày 11/06 sau khi được dời lịch nhận một ngày |
| AR-08 | Một hóa đơn bán hàng 12.000.000 đồng cho cả hai lần giao, lập ngày 12/06 |
| RT-08 | Khách trả 5 chiếc từ DL-82 ngày 12/06 |
| CM-08 | Giảm phải thu 800.000 đồng sau RT-08 |

AR-08 và CM-08 là chứng từ bán hàng với khách, **không phải** hóa đơn cước của VC-02.

Dữ kiện đã xác định hai chuyến 50/25 kg. Không có bằng chứng rằng trước đó đã tồn tại một FO 75 kg trong SAP. Có thể dùng phương án gộp 75 kg làm kiểm tra không khả thi, nhưng phải gắn nhãn “phương án giả định chưa thực hiện”, không biến nó thành lịch sử thật.

### 3.2. Mốc thời gian để gắn đúng chuyến

| Chuyến | Xuất kho | Hẹn đầu | Hẹn đã duyệt | Khách nhận | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| FO-81 | 10/06 08:00 | 10/06 10:00 | 10/06 10:00 | 10/06 09:50 | 10/06 08:05 |
| FO-82 | 11/06 08:30 | 10/06 11:00 | 11/06 11:00 | 11/06 11:20 | 12/06 07:30 |

Khách duyệt dời lịch FO-82 lúc 09:00 ngày 10/06. Hóa đơn AR-08 lập lúc 08:00 ngày 12/06; RT-08 nhận lúc 10:00 cùng ngày.

Các mốc này phục vụ ba phép đối chiếu khác nhau:

1. Giao nhận thực tế xác định chuyến đã thực hiện và lượng thực giao.
2. Hẹn được duyệt là căn cứ đánh giá đúng hẹn.
3. ERP nhận phiếu xuất là mốc tiếp nhận dữ liệu, không phải một chuyến bổ sung.

Khi phiếu DL-82 tới ERP vào 12/06, vẫn dùng ngày xuất thực 11/06 và khóa tham chiếu DL-82 để nối với FO-82. Không tạo chuyến ngày 12/06 vì nhầm ngày nhận dữ liệu với ngày chạy xe.

### 3.3. Biểu cước dùng để kiểm tra

Đối với mỗi chuyến trong ca chính:

```text
Cước trước phụ phí = 200.000 + 8.000 × khối lượng thực giao (kg)
Phụ phí            = 50.000, tính một lần cho mỗi chuyến
Cước chuyến         = cước trước phụ phí + phụ phí hợp lệ
```

VC-02 đề nghị 1.150.000 đồng vì lặp một phụ phí. Chỉ chấp nhận 1.100.000 đồng sau điều chỉnh; ghi nhận riêng vào chi phí bán hàng và chưa chi tiền.

Không tự thêm phí cầu đường, phí chờ, phí đổi ngày, thuế hay cước chiều về. Ngày giao thay đổi không tự động chứng minh phát sinh một phụ phí mới. Nếu làm biến thể có loại phí mới, phải có điều kiện giá và phê duyệt riêng; biến thể đó không làm thay đổi đáp án ca chính.

## 4. Quy trình dựng lại phương án từ chứng từ

### Bước 1 — Chốt phạm vi và trạng thái đang kiểm tra

Lập một phiếu kiểm tra gồm:

- Hệ thống, phiên bản và loại triển khai SAP được dùng.
- Công ty TM01, kho K01, đơn SO-08 và thời điểm chụp dữ liệu.
- Cách tích hợp đang dùng: nhu cầu từ đơn hay delivery; FO và FU thực tế.
- Các chứng từ chỉ đang được xem tài liệu, các thao tác thực sự đã chạy.
- Trạng thái lập kế hoạch, thực hiện, tính cước và tài chính hiện tại.

Không ghi “đã kiểm chứng trên SAP” nếu chỉ thực hiện bảng tính ngoại tuyến. Khi dùng hệ thống thử, không thay đổi cấu hình dùng chung để giải quyết riêng bài này.

### Bước 2 — Lập bảng lượng từ nguồn tới chuyến

Ghi từng dòng theo cấu trúc sau, dùng số FU/stage thật nếu có hệ thống thử:

| Đơn/dòng nguồn | Delivery/dòng | FU/stage thực tế | FO | Chiếc | kg | Mốc xuất |
|---|---|---|---|---:|---:|---|
| SO-08/dòng liên quan | DL-81/dòng liên quan | Điền sau khi truy | FO-81 | 50 | 50 | 10/06 08:00 |
| SO-08/dòng liên quan | DL-82/dòng liên quan | Điền sau khi truy | FO-82 | 25 | 25 | 11/06 08:30 |

Không bịa số dòng hoặc FU để lấp ô trống. Trong bài chỉ đọc tài liệu, ghi “chưa có ID hệ thống; dùng tham chiếu bộ đề”.

Các kiểm soát lượng:

```text
Lượng giao gộp trước trả hàng = 50 + 25 = 75 chiếc
Khối lượng đã vận chuyển    = 50 + 25 = 75 kg
Tải FO-81                   = 50 kg ≤ 50 kg
Tải FO-82                   = 25 kg ≤ 50 kg
```

Phải đối chiếu đủ 75 chiếc, không chỉ kiểm tra từng FO đều dưới tải. Hai FO cùng dưới tải vẫn có thể sai nếu cùng chứa một phần hàng và bỏ thiếu phần khác.

### Bước 3 — Ghi lịch sử thay đổi phân bổ

Nếu có một phương án nháp gộp hàng, lưu trước khi điều chỉnh:

| Nội dung | Trước điều chỉnh | Sau điều chỉnh | Bằng chứng |
|---|---|---|---|
| Lượng gán cho từng FO | Giá trị thực đọc được | Giá trị thực đọc lại | Danh sách nhu cầu/stage |
| Công suất sử dụng | Xe/loại xe và tải cho phép | Xe/loại xe sau lập lại | Dữ liệu công suất |
| Mốc nhận hàng | Hẹn nguồn | Hẹn hiện hành đã duyệt | Phê duyệt đổi lịch |
| Trạng thái FO cũ | Nháp/đã gửi/khác | Còn hiệu lực/hủy/bỏ gán theo quy trình | Nhật ký trạng thái |
| Phạm vi tính cước | Những chuyến và dòng giá cũ | Những chuyến và dòng giá còn hiệu lực | Chi tiết charge |

Chỉ điền “FO cũ” khi thực tế có chứng từ ấy. Trong dữ liệu giấy của TM-08, không tự dựng một mã FO tiền nhiệm.

FO đã hủy hoặc không còn thực hiện không được âm thầm tiếp tục nằm trong tổng cước đang nghiệm thu. Tuy nhiên, hủy kế hoạch không tự chứng minh mọi phí hủy bằng 0: phí như vậy cần điều khoản và bằng chứng riêng, không có trong ca chính.

### Bước 4 — Kiểm tra thực hiện và dữ liệu đến muộn

Đối chiếu chứng từ xuất của từng delivery với FO tương ứng, số lượng, khối lượng và ngày thực tế.

Lần máy quét gửi lại cùng tác vụ lấy 25 chiếc của DL-82 không làm tăng khối lượng vận chuyển lên 50 kg cho FO-82. Tương tự, phiếu xuất DL-82 đến ERP muộn không tạo một lần xuất khác.

Giữ được liên kết:

```text
DL-81 → FO-81 → 50 chiếc/50 kg
DL-82 → FO-82 → 25 chiếc/25 kg
DL-82 gửi lại hoặc tới muộn → vẫn nối về đúng FO-82
```

Không đổi số liệu nghiệp vụ đã có bằng cách thay timestamp cho phù hợp với hóa đơn. Nếu có sai khác thật, giữ bằng chứng và đưa về chủ sở hữu quy trình xác nhận.

## 5. Lập sổ dòng cước thay vì chỉ kiểm tra tổng

### 5.1. Tách ba thành phần giá

Dùng ba dòng logic để tính độc lập:

| Thành phần | Cơ sở | Mức giá | Phạm vi trong bộ đề |
|---|---|---:|---|
| Phí cố định | Số chuyến hợp lệ | 200.000/chuyến | Mỗi FO thực hiện |
| Phí theo tải | Khối lượng thực giao | 8.000/kg | Khối lượng của từng chuyến |
| Phụ phí | Số lần áp dụng hợp lệ | 50.000/lần | Một lần mỗi chuyến |

Đây là cách tổ chức bảng đối chiếu, không phải tên charge type bắt buộc của SAP. Trong hệ thống thử, ghi đúng charge type, calculation sheet, rate table, ngày giá, tiền tệ và đơn vị đang được cấu hình.

Một calculation sheet giúp tổ chức các dòng tính cước và liên hệ dữ liệu giá. Kết quả phụ phí phải được kiểm tra theo điều kiện áp dụng thực tế; việc một dòng xuất hiện trên màn hình không thay thế căn cứ thương mại. [SAP Help: Calculation Sheet and Local Calculation Sheet](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/ea829a471c444a11a7642ffd24c5617e.html?locale=en-US)

### 5.2. Bảng đối chiếu chi tiết nên có gì?

| Trường | Ý nghĩa kiểm soát |
|---|---|
| FO và dòng/stage liên quan | Ngăn lẫn cước giữa chuyến |
| Loại phí trong SAP | Nhận biết đúng bản chất khoản tiền |
| Cơ sở tính, số lượng, đơn vị | Phân biệt kg với số chuyến |
| Mức giá, tiền tệ | Phát hiện dùng sai thang hoặc giá |
| Ngày áp dụng và phiên bản căn cứ | Không lấy giá mới sửa ngược lịch sử |
| Số lần áp dụng | Kiểm tra phụ phí một lần/chuyến |
| Nguồn tự động hoặc chỉnh tay | Tìm một khoản bị tính hai lần |
| Giá trước/sau điều chỉnh | Giải thích chênh lệch |
| Dòng hóa đơn và tham chiếu | Nối khoản đề nghị với khoản kiểm tra |
| Người kiểm tra/phê duyệt và lý do | Tách người tính với người duyệt |

Tùy cấu hình, phụ phí có thể được giải quyết ở cấp khác nhau. Bài kiểm thử cần chứng minh **kết quả thương mại** đúng một lần cho mỗi chuyến, không chỉ nhìn vào cấp header, item hay stage để kết luận mặc nhiên đúng.

Ví dụ, một dòng phụ phí được lấy từ điều kiện giá và một dòng khác được thêm tay cho cùng chuyến có thể gây lặp. Đó là giả thuyết kiểm tra nguyên nhân, không phải kết luận đã biết về cấu hình TM-08.

## 6. Thực hành chính: tính lại và xử lý phụ phí lặp

### 6.1. Đề thực hành

Không xem phần tự đối chiếu ở mục 10 trước khi hoàn thành các bước:

1. Từ SO-08, DL-81/DL-82 và mốc thực hiện, dựng bảng hai chuyến với tải từng chuyến.
2. Tính phí cố định, phí theo kg và phụ phí của từng chuyến theo dữ kiện đã cho.
3. Lập tổng cước trước phụ phí, tổng phụ phí và tổng hợp lệ.
4. So tổng hợp lệ với đề nghị 1.150.000 đồng của VC-02.
5. Chỉ ra số tiền phải loại hoặc điều chỉnh và loại bằng chứng cần có.
6. Phân biệt trường hợp hóa đơn mới là bản đề nghị với trường hợp sai lệch đã được ghi sổ.
7. Xác định ảnh hưởng của RT-08 trả 5 chiếc đến cước hai chuyến đã giao.
8. Chứng minh xử lý lặp DL-82 không làm tăng cước hoặc công nợ.

Phiếu nộp có thể dùng mẫu:

| FO | kg thực giao | Phí cố định | Phí theo kg | Phụ phí | Tổng hợp lệ | Dòng hóa đơn đối ứng |
|---|---:|---:|---:|---:|---:|---|
| FO-81 |  |  |  |  |  | Điền từ hóa đơn |
| FO-82 |  |  |  |  |  | Điền từ hóa đơn |
| Tổng |  |  |  |  |  |  |

Bộ đề chỉ nói có một phụ phí bị lặp trên tổng hóa đơn, không chỉ rõ nó bị gán vào FO-81 hay FO-82. **Không tự kết luận chuyến bị lặp.** Khi có hóa đơn chi tiết, phải truy dòng để xác định; khi chỉ làm bài giấy, ghi “chưa xác định FO của dòng phụ phí lặp, đã xác định chênh lệch tổng”.

### 6.2. Giữ được hai loại “thay đổi phụ phí”

Một thay đổi có thể là:

- **Thay đổi có căn cứ thương mại:** số chuyến thực hiện, điều khoản, tải hoặc sự kiện được chấp thuận làm phát sinh khoản phí hợp lệ khác.
- **Sửa sai do lặp:** loại một dòng cùng bản chất đã được tính trước đó, không tạo dịch vụ mới.

TM-08 thuộc loại thứ hai ở hóa đơn đề nghị. Không mô tả khoản 50.000 đồng bị loại là “nhà vận tải giảm giá” hoặc “khách được chiết khấu” vì không có dữ kiện đó.

Khi chia một nhu cầu thành nhiều chuyến thật, phí tính một lần mỗi chuyến có thể tăng theo số chuyến. Nhưng không được dùng lý do ấy để giữ phụ phí thứ ba cho hai chuyến thực tế.

### 6.3. Phân tích chênh lệch theo ba trục

Đối chiếu lần lượt:

1. **Lượng:** đã vận chuyển bao nhiêu kg, có lặp một delivery hay không?
2. **Giá:** mức giá, đơn vị và ngày hiệu lực đúng chưa?
3. **Số lần áp dụng:** khoản tính một lần/chuyến có bị nhân theo item, stage hay chứng từ gửi lại không?

Nếu kg và mức giá đều đúng nhưng tổng còn lệch bằng một phụ phí, khoanh vùng các dòng phụ phí trước. Đây là hướng điều tra theo dữ liệu, không thay thế kiểm tra từng dòng hóa đơn.

Không sửa 25 kg thành một số khác để ép tổng ra 1.150.000. Giá đúng nhưng lượng sai vẫn là hóa đơn sai.

## 7. Điểm chặn trước settlement và hóa đơn

### 7.1. Đối chiếu từ TM sang MM/FI khi luồng áp dụng

Ở luồng settlement truyền thống được cấu hình phù hợp, freight settlement document, viết tắt FSD, mang thông tin cước từ TM sang MM để hình thành chứng từ mua dịch vụ và nghiệm thu phục vụ kiểm tra hóa đơn. FSD có thể chứa một hoặc nhiều FO; vì vậy không dùng số lượng FSD làm số lượng chuyến. [SAP Learning: Creating Freight Settlement Documents](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/creating-freight-settlement-documents)

Một chuỗi đối chiếu cần thấy là:

```text
FO có dữ liệu thực hiện và dòng cước đã kiểm tra
    → FSD hoặc luồng xác nhận chi phí đúng với phiên bản triển khai
        → chứng từ mua dịch vụ/nghiệm thu nếu được luồng đó tạo
            → kiểm tra hóa đơn VC-02
                → công nợ và hạch toán chi phí
```

Không giả định mọi bản Public Edition, Private Edition hay TM tách rời có cùng chứng từ, tên ứng dụng và trạng thái. Nếu hệ thống thử dùng luồng khác, ghi lại luồng thực tế và vẫn nối được từ dòng cước đến khoản phải trả.

Tại mỗi ranh giới, kiểm tra:

- Phạm vi chỉ gồm hai chuyến FO-81/FO-82.
- Các dòng giá chuyển tiếp giữ đúng bản chất, lượng, tiền tệ.
- Tổng không bị cộng hai lần vì một chứng từ điều chỉnh cùng tồn tại với chứng từ gốc.
- Tham chiếu hóa đơn không nhầm sang AR-08 hoặc CM-08 của khách.
- Không có khoản thanh toán VC-02 được tự tạo trong bài.

### 7.2. Hóa đơn chưa ghi sổ

Nếu 1.150.000 đồng mới là bản đề nghị:

1. Giữ bản gốc và kết quả so chênh lệch.
2. Khoanh vùng phụ phí lặp theo dòng chi tiết.
3. Yêu cầu xử lý/điều chỉnh theo quy trình được cấp quyền trong môi trường thử.
4. Chỉ chấp nhận giá trị đã kiểm tra.
5. Ghi tham chiếu giữa bản đề nghị và bản cuối, không ghi cả hai như hai khoản nợ.

Thao tác lưu nháp hoặc giữ chờ không có nghĩa đã được phép thanh toán. Bài không quy định dung sai hệ thống nên không tự đặt một ngưỡng để chấp nhận sai 50.000 đồng.

### 7.3. Sai lệch đã được ghi sổ

Nếu học viên tạo biến thể “đã ghi 1.150.000”, phải khôi phục dữ liệu sau bài. Khi đó không sửa trực tiếp dữ liệu lịch sử để trông như chưa từng sai.

Quy trình sửa phụ thuộc chứng từ và trạng thái. SAP mô tả cơ chế charge correction/credit memo cùng khả năng đảo và ghi lại theo quy trình thay đổi. Cần kiểm tra đúng điều kiện phiên bản, loại FSD và trạng thái trước khi chọn cách sửa; không mặc định một dòng âm thủ công có thể áp dụng cho mọi trường hợp. [SAP Learning: Correcting Freight Charges](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/correcting-freight-charges)

Bảng kiểm tra sau điều chỉnh phải trả lời:

| Câu hỏi | Yêu cầu |
|---|---|
| Khoản nào bị sửa? | Đúng dòng phụ phí trùng |
| Đã đảo/giảm hay đảo toàn bộ rồi ghi lại? | Thể hiện rõ theo luồng thật |
| Còn bao nhiêu chi phí thuần? | Khớp giá trị hợp lệ |
| Còn bao nhiêu công nợ VC-02? | Khớp số phải trả sau điều chỉnh |
| Có chi tiền không? | Ca chính chưa chi |
| Chứng từ gốc còn truy được không? | Có, cùng lý do và người duyệt |

Nếu đã ghi chi phí ở nghiệm thu dịch vụ, hóa đơn khớp không phải một dịch vụ vận tải mới để ghi thêm chi phí lần nữa. Đối chiếu bút toán thật của hệ thống, khoản dồn tích/chờ hóa đơn và công nợ; không suy từ số chứng từ rằng chi phí đã nhân lên.

## 8. Nhánh độc lập: hai đơn 30 kg và 25 kg trên xe 50 kg

### 8.1. Đề kiểm tra chia tải

Đặt lại dữ liệu về nhánh thử riêng. Hai đơn độc lập cùng tuyến có tải 30 kg và 25 kg. Xe chỉ chở tối đa 50 kg.

Thực hiện hoặc mô tả các kiểm tra:

1. Thử gán cả hai nhu cầu vào một chuyến xe 50 kg.
2. Lưu bằng chứng đánh giá tải.
3. Lập lại phương án giữ nguyên hai nhu cầu, không giảm số lượng yêu cầu.
4. Kiểm tra phương án hai chuyến nếu có đủ công suất được chấp nhận.
5. Tạo tình huống nhà vận tải từ chối chuyến thứ hai.
6. Chứng minh 25 kg vẫn còn chờ phân công và chưa được báo giao xong.
7. Ghi trách nhiệm cập nhật thời gian dự kiến, không tự bịa ETA.

Ở đây chưa có mã hai đơn hay mã FO thật được cấp. Bảng dưới chỉ dùng “nhu cầu 30 kg” và “nhu cầu 25 kg” làm nhãn phân biệt. Không biến nhãn này thành số chứng từ SAP.

| Thành phần | Trước lập lại kế hoạch | Sau lập lại kế hoạch |
|---|---|---|
| Tổng nhu cầu | 55 kg | 55 kg |
| Tải một xe trong phương án gộp | 55 kg | Không còn dùng phương án vượt tải |
| Nhu cầu thứ nhất | 30 kg | Gán cho công suất hợp lệ hoặc còn chờ |
| Nhu cầu thứ hai | 25 kg | Gán cho công suất hợp lệ hoặc còn chờ |
| Trạng thái thực hiện | Chưa được suy là đã giao | Phải theo thực hiện thật |

Không buộc phải tách nhu cầu 25 kg thành 20 kg và 5 kg. Điều đó là một phương án khác, cần điều kiện giao từng phần, khả năng xử lý nhu cầu và phê duyệt thích hợp. Dữ kiện hiện tại đủ để dùng hai nhu cầu nguyên vẹn trong hai chuyến nếu có công suất.

### 8.2. Khi nhà vận tải từ chối

Nếu chuyến thứ hai bị từ chối:

- Giữ nguyên 25 kg trong nhu cầu mở/chờ phân công theo trạng thái thật.
- Không gắn xác nhận giả cho nhà vận tải.
- Không đưa 25 kg trở lại chuyến đầu nếu làm xe vượt tải.
- Ghi người xử lý lựa chọn công suất hoặc thương lượng lại lịch.
- Chỉ cập nhật ETA khi có căn cứ về phương tiện, lịch và xác nhận liên quan.
- Phân biệt “đã tạo FO nháp” với “đã có nhà vận tải nhận chuyến”.

Nhánh thử này chưa cung cấp biểu cước riêng, hóa đơn hoặc phí hủy/đổi. Vì thế bài chỉ kết luận về công suất và trạng thái. Không lấy 1.100.000 của FO-81/82 gán sang hai đơn độc lập, cũng không công nhận một phụ phí mới nếu chưa có căn cứ giá.

Một mô hình giá mở rộng có thể viết:

```text
Tổng cước hợp lệ = tổng(phí cố định từng chuyến
                        + phí tải thực tế từng chuyến
                        + phụ phí có căn cứ từng chuyến)
```

Nhưng chỉ điền số khi biểu cước được xác nhận áp dụng cho nhánh đó. Công thức không tự tạo ra quyền chấp nhận hóa đơn.

## 9. Các lỗi chủ động và tiêu chí nghiệm thu

Thực hiện trên bản sao dữ liệu thử, khôi phục sau từng phép thử.

| Mã kiểm tra | Lỗi đưa vào | Phải phát hiện hoặc giữ được |
|---|---|---|
| KT-01 | Cộng 50 kg và 25 kg vào cùng xe 50 kg | Phương án 75 kg không được nghiệm thu |
| KT-02 | Cùng dòng DL-82 xuất hiện ở hai FO đang tính tiền | Phát hiện gán/đối chiếu trùng, không chấp nhận 100 kg |
| KT-03 | Thêm một phụ phí 50.000 vào tổng hai chuyến | Chênh lệch được truy tới dòng phụ phí, không đổi kg |
| KT-04 | Lấy 70 kg sau trả hàng làm tải đã giao | Phát hiện nhầm giữa lượng bán thuần và lượng vận chuyển |
| KT-05 | Dùng ngày ERP nhận DL-82 tạo FO ngày 12/06 | Không có chuyến mới do độ trễ dữ liệu |
| KT-06 | Tính phụ phí một lần cho toàn hóa đơn thay vì mỗi chuyến | Phát hiện thiếu phụ phí của một trong hai chuyến |
| KT-07 | Lưu lại kết quả tính cước hoặc nhận lại cùng hóa đơn | Không tăng khoản nợ/chi phí do thao tác lặp |
| KT-08 | Chuyến thứ hai của nhánh 55 kg bị từ chối | 25 kg còn mở, không báo đã giao đủ |
| KT-09 | Một dòng đã sửa nhưng FSD/hóa đơn vẫn giữ tổng cũ | Chưa đạt; phải nối được trạng thái và số tiền cuối |
| KT-10 | Nộp tổng đúng nhưng không chỉ được chứng từ nguồn | Chưa đủ bằng chứng nghiệm thu |

Lưu ý KT-01 là phương án giả định để kiểm tra giới hạn, không phải lịch sử thật của FO-81.

Mỗi kết quả cần ghi “đã chạy trên hệ thống thử”, “đã tính ngoại tuyến” hoặc “mới mô tả thiết kế”. Không đánh dấu PASS một phép chạy chưa thực hiện.

## 10. Tự đối chiếu sau khi làm bài

### 10.1. Cước hai chuyến của ca chính

| Chuyến | Phí cố định | Phí theo kg | Cước trước phụ phí | Phụ phí một lần | Cước hợp lệ |
|---|---:|---:|---:|---:|---:|
| FO-81, 50 kg | 200.000 | 400.000 | 600.000 | 50.000 | 650.000 |
| FO-82, 25 kg | 200.000 | 200.000 | 400.000 | 50.000 | 450.000 |
| Tổng | 400.000 | 600.000 | 1.000.000 | 100.000 | 1.100.000 |

Kiểm tra độc lập:

```text
Phí cố định       = 2 × 200.000              =   400.000
Phí theo khối lượng = (50 + 25) × 8.000      =   600.000
Phụ phí hợp lệ    = 2 × 50.000               =   100.000
Tổng                                      = 1.100.000

Đề nghị VC-02                              = 1.150.000
Giá trị chấp nhận                          = 1.100.000
Chênh lệch cần xử lý                       =    50.000
```

Theo dữ kiện lỗi đã cho, tổng phụ phí bị đề nghị tương đương 150.000 thay vì 100.000. Bộ đề chưa chỉ ra FO bị lặp nên chỉ kết luận được bản chất và số tiền chênh lệch; cần hóa đơn chi tiết để gán đúng dòng/FO.

Phụ phí trên hồ sơ cuối giảm 50.000 so với bản đề nghị sai. Không phải số chuyến giảm từ ba xuống hai: vẫn chỉ có hai chuyến hợp lệ trong bộ đề.

### 10.2. Tại sao không lấy 70 kg để tính lại?

Hai chuyến đã vận chuyển 75 chiếc, tương đương 75 kg. Khách trả 5 chiếc sau đó làm lượng bán thuần còn 70 chiếc, nhưng không xóa phần dịch vụ vận tải đã thực hiện.

Nếu lấy 70 kg:

```text
Phí tải bị tính thiếu = 5 × 8.000 = 40.000 đồng
```

Đó là sai cơ sở tính. Không tự tạo một khoản cước thu hồi hay một credit cước cho RT-08 vì bộ đề không cung cấp hợp đồng cho dịch vụ đó.

Sau RT-08, tồn kho lô L8 là 30 chiếc:

- A01: 10 chiếc trong HU-81.
- A02: 15 chiếc trong HU-82 và 5 chiếc trả lại trong HU-RT08.

Các số này hỗ trợ đối chiếu hàng hóa; không phải lượng đã vận chuyển của FO-81/FO-82.

### 10.3. Đối chiếu ngày và mức độ đúng hẹn

- FO-81 tới lúc 09:50, sớm 10 phút so với 10:00.
- FO-82 tới lúc 11:20 ngày 11/06, trễ 20 phút theo hẹn mới 11:00 ngày 11/06.
- So hẹn gốc 11:00 ngày 10/06, FO-82 trễ 24 giờ 20 phút.
- DL-82 xuất 08:30 ngày 11/06, ERP nhận 07:30 ngày 12/06: trễ ghi nhận 23 giờ.

Không khoản nào trong các chênh lệch thời gian này tự làm phát sinh một phụ phí ngoài 50.000/chuyến đã cho.

### 10.4. Giá trị kế toán cần giữ

Theo giả định ca chính, sau chấp nhận hóa đơn cước đã điều chỉnh:

| Chỉ tiêu | Số kiểm soát |
|---|---:|
| Chi phí cước bán hợp lệ | 1.100.000 |
| Phải trả VC-02, chưa thanh toán | 1.100.000 |
| Tiền chi VC-02 trong ca này | 0 |
| Khoản phụ phí lặp không chấp nhận | 50.000 |

Cước giao cho khách không được cộng vào giá nhập HH-08 trong bài. Khoản 1.000.000 của VC-01 là **cước mua**, khác với 1.100.000 cước bán của VC-02. Cùng xuất hiện số 1.000.000 không làm hai khoản trở thành một.

Đối chiếu kết quả thương mại của TM-08 khi cần kiểm tra liên hệ:

```text
Doanh thu thuần                      = 11.200.000
Giá vốn thuần, gồm cước mua          =  7.700.000
Lãi gộp                             =  3.500.000
Trừ cước bán VC-02                   =  1.100.000
Phần còn lại sau cước bán            =  2.400.000
```

Không ghi thêm 1.100.000 lần thứ hai khi nhận hóa đơn nếu cùng chi phí đã được ghi đúng ở bước nghiệm thu trong hệ thống thử.

### 10.5. Kết quả nhánh quá tải

```text
Tổng nhu cầu              = 30 + 25 = 55 kg
Sức chở một xe            =          50 kg
Vượt sức chở              =           5 kg
```

Một phương án hai chuyến có thể chở nguyên nhu cầu 30 kg và 25 kg nếu được bố trí, xác nhận công suất và lịch phù hợp. Nếu nhà vận tải từ chối chuyến thứ hai, 25 kg phải còn chờ phân công, không biến mất khỏi báo cáo.

Không có đáp án tiền cước hoặc ETA bắt buộc cho nhánh này vì không được cấp đủ dữ kiện tương ứng.

## 11. Hồ sơ bàn giao một lần nghiệm thu

Một hồ sơ tốt không cần nhiều ảnh chụp giống nhau, nhưng phải tái hiện được chuỗi lập luận:

1. **Phạm vi:** TM01/K01, SO-08, FO-81/82, nhánh đang dùng, thời điểm và môi trường.
2. **Lượng:** liên kết delivery → FU/stage nếu có → FO; 50/25 kg, tổng 75 kg, mỗi xe không quá 50 kg.
3. **Thời gian:** xuất thực, lịch đã duyệt, nhận thực và thời điểm ERP nhận phiếu.
4. **Giá:** biểu cước, đơn vị, cơ sở tính và số lần phụ phí.
5. **Chênh lệch:** bản đề nghị 1.150.000, bảng giải thích 50.000 lặp, bản chấp nhận 1.100.000.
6. **Chứng từ sau sửa:** quan hệ với FSD/chứng từ dịch vụ/hóa đơn/công nợ theo luồng thực tế; không cộng gộp chứng từ gốc và chứng từ điều chỉnh như các dịch vụ độc lập.
7. **Chống lặp:** cùng DL-82, tác vụ quét hoặc hóa đơn được xử lý lại không tăng tổng lượng và tiền.
8. **Ngoại lệ:** nhánh 55 kg, công suất từ chối, dữ kiện giá/ETA còn thiếu và người chịu trách nhiệm.
9. **Giới hạn xác minh:** bài tính giấy hay đã chạy thử; những chức năng chỉ mới đọc tài liệu.

Chỉ nghiệm thu khi người khác có thể đi từ dòng hóa đơn về đúng chuyến và dòng nguồn, đồng thời kiểm tra ngược từ nhu cầu ban đầu ra lượng đã vận chuyển. Một tổng đúng tình cờ không thay thế được hai chiều đối chiếu này.

## 12. Tài liệu SAP để đối chiếu tiếp

- [Defining Transportation Documents](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-transportation-management/defining-transportation-documents_d7d89319-e8ad-44b3-9eb3-b77eb576bf4e): quan hệ giữa nhu cầu và công suất.
- [Creating Transportation Plans](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-transportation-management/creating-transportation-plans_f86e8eca-4d10-406c-ac36-67d367e158ac): thao tác lập kế hoạch và thay đổi gán nhu cầu.
- [Calculation Sheet and Local Calculation Sheet](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/ea829a471c444a11a7642ffd24c5617e.html?locale=en-US): tổ chức các dòng tính cước.
- [Creating Freight Settlement Documents](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/creating-freight-settlement-documents): chuyển dữ liệu settlement để kiểm tra hóa đơn.
- [Correcting Freight Charges](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/correcting-freight-charges): sửa cước với lịch sử chứng từ và điều kiện trạng thái.

Khi thực hiện trên SAP, chọn tài liệu khớp phiên bản triển khai. Các phép tính và tiêu chí của TM-08 trong bài là dữ liệu học tập độc lập; đường đi màn hình, loại chứng từ và mức độ tự động phải được xác nhận trên môi trường thử.
