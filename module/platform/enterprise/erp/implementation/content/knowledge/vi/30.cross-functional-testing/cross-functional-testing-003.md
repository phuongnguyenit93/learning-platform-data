# Trả hàng, giao thiếu, giao nhiều đợt và hóa đơn điều chỉnh

## 1. Mục tiêu: kiểm thử một quy trình xuyên suốt các phòng ban

Một giao dịch mua bán trong ERP thường đi qua nhiều nhóm: mua hàng, quản lý nhà cung cấp, kho, vận tải, bán hàng, chăm sóc khách hàng, kế toán công nợ, kế toán kho và tài chính. Mỗi nhóm có thể thao tác đúng phần việc của mình nhưng toàn quy trình vẫn sai nếu dữ liệu bàn giao không khớp. Ví dụ, kho đã giao một phần đơn hàng nhưng hệ thống bán hàng lập hóa đơn toàn bộ; khách trả hàng nhưng tồn kho không tăng lại; phiếu xuất được máy quét gửi hai lần làm giảm tồn hai lần; hoặc credit note giảm công nợ nhưng không liên kết với lần trả hàng.

Kiểm thử liên phòng ban (cross-functional testing) xác nhận các sự kiện và dữ liệu đi qua đúng hệ thống, đúng người, đúng trạng thái và đúng thời điểm. Bài học này tập trung vào bốn tình huống thường tạo ra lỗi liên kết:

- Giao hàng thiếu so với đơn đặt hàng hoặc đơn bán.
- Giao hàng thành nhiều đợt nhưng chỉ lập hóa đơn theo số lượng thực giao.
- Khách hàng trả lại một phần hàng đã giao và cần điều chỉnh hóa đơn/công nợ.
- Một sự kiện hoặc thông điệp bị gửi lại nhưng không được ghi nhận hai lần.

Trong module **ERP_IMPLEMENTATION**, mục tiêu là kiểm tra từ đơn mua/đơn bán đến nhập kho, xuất kho, vận tải, hóa đơn, credit note, thu tiền và khóa sổ. Người kiểm thử phải chứng minh không chỉ từng chứng từ đúng mà cả quan hệ giữa chúng đúng.

Sau bài học, người học có thể:

1. Xây dựng kịch bản end-to-end và xác định điểm bàn giao giữa các phòng ban.
2. Kiểm tra đơn hàng, giao nhận nhiều đợt, số lượng còn mở và hóa đơn.
3. Kiểm thử trả hàng theo đúng chứng từ giao, lot, kiện và vị trí kho.
4. Xác nhận credit note điều chỉnh đúng doanh thu và công nợ.
5. Kiểm soát replay/idempotency cho phiếu xuất, phiếu trả và thông điệp tích hợp.
6. Đối chiếu số lượng, giá trị tồn, giá vốn, doanh thu, công nợ và vận tải.
7. Tổ chức SIT/UAT, quản lý lỗi, lưu bằng chứng và nghiệm thu liên phòng ban.

**Đầu ra cần có** là ma trận kịch bản kiểm thử, test data, expected result, log giao dịch, bằng chứng đối chiếu, defect log, quyết định retest và chữ ký của các process owner.

## 2. Nguyên tắc thiết kế kiểm thử liên phòng ban

### 2.1. Kiểm thử theo sự kiện nghiệp vụ

Một kịch bản nên bắt đầu từ sự kiện có ý nghĩa kinh doanh, ví dụ:

- PO được duyệt.
- Hàng được nhận tại kho.
- Invoice được ghi nhận.
- SO được xác nhận.
- Hàng được xuất và khách nhận.
- Khách yêu cầu trả hàng.
- Kho nhận lại và xác định tình trạng hàng.
- Kế toán phát hành credit note.
- Khách thanh toán.

Mỗi sự kiện phải tạo hoặc cập nhật trạng thái ở các hệ thống liên quan. Người kiểm thử cần kiểm tra cả sự kiện gốc và kết quả lan truyền.

### 2.2. Một giao dịch xuyên suốt, nhiều lớp kiểm tra

Đối với một đơn hàng, có thể cần đối chiếu:

- Order quantity và ordered amount.
- Received/shipped/returned quantity.
- Open quantity và backorder.
- Invoice quantity và credit quantity.
- Warehouse location, lot/serial và stock status.
- Unit cost, freight allocation, revenue và COGS.
- AR/AP open balance và payment application.
- Event ID, source document ID, target document ID và retry count.

### 2.3. Phân biệt kiểm thử tích hợp và kiểm thử đơn vị

- Unit test kiểm tra logic của một thành phần, ví dụ tính giá hoặc validation số lượng.
- Integration test kiểm tra dữ liệu được trao đổi đúng giữa hai hệ thống.
- End-to-end test kiểm tra toàn bộ chuỗi nghiệp vụ từ đầu đến cuối.
- Cross-functional UAT xác nhận quy trình có thể được các phòng ban sử dụng và kiểm soát trong thực tế.

Một test case có thể bao gồm nhiều loại kiểm tra, nhưng phải ghi rõ phạm vi và bằng chứng.

### 2.4. Không cộng dồn các nhánh độc lập

Các phép thử như giao thiếu, khách giảm số lượng sau khi pick, hàng chờ kiểm, xe quá tải hoặc replay phiếu xuất cần được chạy trên dataset reset riêng nếu chúng làm thay đổi tồn kho hoặc chứng từ. Không cộng kết quả của các nhánh này vào ca chính TM-08.

## 3. Phạm vi và dữ liệu nền của tình huống TM-08

### 3.1. Quy ước

- Công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam.
- Chốt sổ lúc 23:59 ngày 30/06/2026.
- Ca chính dùng VND; thuế, chiết khấu và chênh lệch tỷ giá bằng 0.
- Hàng HH-08 tính theo chiếc, mỗi chiếc nặng 1 kg.
- Tồn đầu, phải thu và phải trả đầu kỳ bằng 0.
- Hàng trả lại đủ điều kiện bán.
- Giá mua ban đầu 100.000 đồng/chiếc.
- Cước mua phân bổ theo số lượng cho cả 100 chiếc, kể cả phần đã bán.
- Cước giao hàng cho khách được hạch toán riêng vào chi phí bán hàng, không cộng vào giá nhập.

### 3.2. Dữ liệu mua hàng và nhận hàng

| Chứng từ | Ngày | Số lượng | Giá trị | Kết quả |
|---|---|---:|---:|---|
| PR-08 | 01/06 | 100 | | Được duyệt |
| PO-08 | 02/06 | 100 | 10.000.000 | Đặt mua NCC-08 |
| GR-81 / IV-81 | 04/06 | 60 | 6.000.000 | Nhập lô L8, HU-81, vị trí A01 |
| GR-82 / IV-82 | 07/06 | 40 | 4.000.000 | Nhập cùng lô L8, HU-82, vị trí A02 |

Ngày 05/06, HOLD-08 đình chỉ mua mới do đề nghị thay đổi tài khoản nhà cung cấp. PO-08 cũ còn 40 chiếc. Trưởng mua phê duyệt tiếp nhận nốt đơn cũ, không mở quyền đặt mua mới. Kế toán khóa thanh toán độc lập cho đến khi kiểm soát viên xác minh qua đầu mối đã đăng ký ngày 16/06. Hồ sơ đổi ngân hàng bị bác; tiếp tục dùng tài khoản cũ đã xác minh. Không cho người đề nghị tự gỡ khóa.

### 3.3. Dữ liệu bán hàng, giao hàng và trả hàng

| Chứng từ | Ngày/giờ | Số lượng/giá trị | Kết quả |
|---|---|---|---|
| SO-08 | 09/06 | 75 chiếc × 160.000 = 12.000.000 | Bán chịu cho KH-08 |
| DL-81 / FO-81 | 10/06 | 50 chiếc | Xuất từ A01/HU-81 |
| DL-82 / FO-82 | 11/06 | 25 chiếc | Xuất từ A02/HU-82 |
| AR-08 | 12/06 08:00 | 12.000.000 | Một hóa đơn cho cả hai lần giao |
| RT-08 / CM-08 | 12/06 10:00 | 5 chiếc / 800.000 | Trả 5 chiếc từ DL-82, giảm phải thu |
| RC-08 | 20/06 | 8.000.000 | Khách thanh toán, tham chiếu AR-08 |

Hàng trả từ DL-82 thuộc lô L8, nhập lại trong kiện mới HU-RT08 tại A02. Yêu cầu RT-08 được gửi lại phải giữ nguyên mã, không tạo lần nhập kho hoặc credit note thứ hai.

### 3.4. Cước mua và cước giao hàng

- IN-08: cước mua 1.000.000 của VC-01, phân bổ cho 100 chiếc, tương đương 10.000 đồng/chiếc.
- FO-81: 50 kg; cước trước phụ phí 600.000, phụ phí một lần 50.000, tổng 650.000.
- FO-82: 25 kg; cước trước phụ phí 400.000, phụ phí một lần 50.000, tổng 450.000.
- VC-02 yêu cầu 1.150.000 do lặp một phụ phí; chỉ chấp nhận 1.100.000 sau điều chỉnh. Khoản này là chi phí bán hàng và chưa thanh toán.

## 4. Vai trò và trách nhiệm trong kịch bản

| Nhóm | Trách nhiệm | Bằng chứng |
|---|---|---|
| Mua hàng | PR, PO, xác nhận điều kiện tiếp tục đơn cũ | PR-08, PO-08, phê duyệt tiếp tục 40 chiếc |
| Master data/kiểm soát nhà cung cấp | Xác minh mã đăng ký và tài khoản ngân hàng | Hồ sơ xác minh ngày 16/06, kết quả bác đổi tài khoản |
| Kho nhận hàng | GR, lot, kiện, vị trí và tình trạng nhận | GR-81, GR-82, HU-81, HU-82 |
| Kế toán AP | Match invoice với PO/GR, xử lý cước mua | IV-81, IV-82, IN-08 |
| Bán hàng | SO, giá bán, hạn mức và hóa đơn | SO-08, AR-08 |
| Kho xuất hàng | Pick, pack, ship, quản lý replay | DL-81, DL-82, log máy quét |
| Vận tải | Chuyến, giờ hẹn, trọng lượng và phụ phí | FO-81, FO-82, bằng chứng giao nhận |
| Chăm sóc khách hàng | Tiếp nhận yêu cầu trả và lý do | RT-08, xác nhận KH-08 |
| Kho nhận trả | Kiểm tra hàng, tạo kiện và nhập lại đúng vị trí | HU-RT08, receipt/return movement |
| Kế toán AR | Credit note, điều chỉnh công nợ và thu tiền | CM-08, AR-08, RC-08 |
| Kế toán kho/GL | Giá vốn, tồn kho và đối soát cuối kỳ | Inventory valuation, COGS, GL |

Người lập, người duyệt và người xác nhận các bước trọng yếu phải được phân tách theo ma trận phân quyền. Người tạo yêu cầu trả hàng không tự duyệt credit note hoặc tự điều chỉnh tồn kho.

## 5. Sơ đồ luồng end-to-end

~~~mermaid
flowchart TD
    A["PR-08 / PO-08 được duyệt"] --> B["GR-81: nhận 60"]
    B --> C["IV-81: hóa đơn 6m"]
    C --> D["HOLD-08: dừng mua mới"]
    D --> E["Duyệt tiếp tục PO cũ"]
    E --> F["GR-82: nhận 40"]
    F --> G["IV-82: hóa đơn 4m"]
    G --> H["IN-08: phân bổ cước mua 1m"]
    H --> I["SO-08: bán 75"]
    I --> J["DL-81: giao 50"]
    I --> K["DL-82: giao 25"]
    J --> L["AR-08: hóa đơn 12m"]
    K --> L
    L --> M["RT-08: nhận trả 5"]
    M --> N["CM-08: giảm AR 0.8m"]
    N --> O["RC-08: thu 8m"]
    O --> P["Đối soát tồn, COGS, AR/AP và GL"]
~~~

Sơ đồ thể hiện thứ tự nghiệp vụ chính. Các phép thử lỗi như replay, giao thiếu hoặc đổi số lượng sau pick phải chạy riêng và có trạng thái reset được xác nhận.

## 6. Kịch bản mua hàng và nhận hàng nhiều đợt

### 6.1. Kiểm tra đơn mua và số lượng còn mở

PO-08 có 100 chiếc, đơn giá 100.000 đồng, tổng 10.000.000. Lần nhận thứ nhất GR-81 nhận 60 chiếc, số lượng còn mở là 40. Ngày 05/06, HOLD-08 đình chỉ mua mới. Kiểm thử phải chứng minh:

- Không tạo được PO mới cho NCC-08 trong thời gian hold.
- PO-08 cũ vẫn giữ 40 chiếc còn mở.
- Trưởng mua duyệt tiếp tục nhận phần còn lại của PO cũ.
- GR-82 nhận đúng 40 chiếc ngày 07/06.
- Tổng nhận của PO-08 là 100, không phải 140.
- Không tự mở lại quyền mua mới sau khi nhận xong đơn cũ.

### 6.2. Kiểm tra GR-81 và IV-81

Ngày 04/06, nhận 60 chiếc lô L8 vào HU-81 tại A01. IV-81 trị giá 6.000.000. Match ba chiều:

1. PO-08: 100 chiếc theo đơn giá 100.000.
2. GR-81: nhận 60 chiếc đạt yêu cầu.
3. IV-81: hóa đơn 6.000.000 tương ứng 60 chiếc.

Invoice không được ghi nhận như đã nhận đủ 100 chiếc. Phần 40 chiếc còn lại tiếp tục open theo PO.

### 6.3. Kiểm tra GR-82 và IV-82

Ngày 07/06, sau phê duyệt tiếp tục đơn cũ, GR-82 nhận 40 chiếc cùng lô L8 vào HU-82 tại A02. IV-82 trị giá 4.000.000. Tổng hai GR là 100; tổng hai invoice là 10.000.000. Kiểm tra PO-08 được đóng số lượng sau khi nhận đủ và các hóa đơn không trùng nhà cung cấp/số hóa đơn/giá trị.

### 6.4. Kiểm soát thay đổi nhà cung cấp

NCC-88 có cùng mã đăng ký DK08 nhưng khai tài khoản khác. Không tự tạo thành nhà cung cấp hoạt động hoặc tự thay tài khoản NCC-08. Tách người yêu cầu, người xác minh và trưởng mua phê duyệt. Payment hold chỉ được gỡ bởi người có thẩm quyền sau khi xác minh qua đầu mối đã đăng ký. Việc nhận nốt PO cũ không tự động gỡ payment hold.

## 7. Kiểm thử phân bổ cước mua vào tồn kho

### 7.1. Quy tắc phân bổ

IN-08 là cước mua 1.000.000 cho 100 chiếc. Phân bổ theo số lượng cho toàn bộ lô, kể cả số đã bán:

\[
\text{Cước mua/chiếc} = 1.000.000 / 100 = 10.000\ \text{VND}
\]

\[
\text{Giá vốn đơn vị} = 100.000 + 10.000 = 110.000\ \text{VND}
\]

Không phân bổ cước mua chỉ cho 30 chiếc còn tồn; cách đó làm tăng sai giá vốn tồn kho và giảm sai giá vốn hàng đã bán.

### 7.2. Kết quả mong đợi

- Giá trị hàng mua: 10.000.000.
- Cước mua được vốn hóa: 1.000.000.
- Giá trị lô sau phân bổ: 11.000.000.
- Giá vốn đơn vị: 110.000.
- Tất cả 100 chiếc cùng lô L8 có giá vốn nhất quán, trừ khi có khác biệt được quy định rõ.

### 7.3. Kiểm tra cross-functional

Kế toán AP xác nhận IN-08 và vendor VC-01; kế toán kho xác nhận landed cost allocation; kho xác nhận 100 chiếc thuộc lô L8; GL xác nhận giá trị được phân bổ đúng tài khoản. Phần cước liên quan 70 chiếc bán ròng trở thành COGS; phần của 30 chiếc còn lại nằm trong tồn kho.

## 8. Kiểm thử đơn bán và giao hàng thành nhiều đợt

### 8.1. Kiểm tra SO-08

Ngày 09/06, SO-08 bán chịu 75 chiếc HH-08 cho KH-08 với đơn giá 160.000 đồng:

\[
75 \times 160.000 = 12.000.000\ \text{VND}
\]

Hạn mức tín dụng còn 13.000.000 trước khi bán; đơn 12.000.000 nằm trong hạn mức. Kiểm thử phải xác nhận:

- Customer KH-08 và pháp nhân bán đúng.
- Item HH-08, đơn vị chiếc và đơn giá 160.000 hợp lệ.
- Hạn mức được kiểm tra tại thời điểm xác nhận đơn.
- Số lượng khả dụng đủ 75 chiếc.
- Đơn bán không bị nhân đôi khi nhận lại cùng thông điệp.

### 8.2. Giao hai đợt

SO-08 được thực hiện qua hai chuyến:

| Delivery | Ngày | Số lượng | Nguồn kho |
|---|---|---:|---|
| DL-81 | 10/06 | 50 | A01, HU-81 |
| DL-82 | 11/06 | 25 | A02, HU-82 |
| **Tổng** | | **75** | |

Hệ thống phải giữ quan hệ SO-08 → DL-81/DL-82. Sau DL-81, số lượng còn mở của đơn là 25, không được đóng SO-08 hoặc lập hóa đơn toàn bộ 75 nếu policy yêu cầu invoice theo hàng đã giao. Sau DL-82, tổng giao đạt 75 và số lượng còn mở bằng 0.

### 8.3. Không trừ tồn hai lần khi máy quét gửi lại

Khi xác nhận DL-82, máy quét gửi lại cùng tác vụ lấy 25 chiếc. Hệ thống phải nhận diện cùng transaction/task ID:

- Lần đầu ghi giảm 25 chiếc từ A02.
- Lần gửi lại không tạo goods issue thứ hai.
- Không tạo shipment, delivery note hoặc freight order thứ hai.
- Log lần nhận lại vẫn được lưu để audit.

Đối chiếu sau hai lần nhận thông điệp phải cho thấy chỉ một lần xuất 25 chiếc. Đây là kiểm thử idempotency giữa thiết bị kho, middleware và ERP.

### 8.4. Kiểm tra một hóa đơn cho hai lần giao

Ngày 12/06 lúc 08:00, AR-08 lập một hóa đơn 12.000.000 cho cả DL-81 và DL-82. Kiểm thử:

- Invoice reference liên kết cả hai delivery IDs.
- Tổng quantity trên invoice bằng 75.
- Tổng amount bằng 12.000.000.
- Không có hóa đơn thứ hai cho cùng 75 chiếc.
- Không invoice phần chưa giao hoặc giao trùng.
- AR posting và revenue posting có cùng kỳ, pháp nhân và customer.

Nếu cấu hình doanh nghiệp lập invoice theo từng delivery, expected result phải điều chỉnh theo policy được phê duyệt. Với ca TM-08, yêu cầu cụ thể là một hóa đơn AR-08 cho cả hai lần giao.

## 9. Kiểm thử trả hàng và điều chỉnh hóa đơn

### 9.1. Tiếp nhận RT-08

Ngày 12/06 lúc 10:00, sau khi AR-08 được lập lúc 08:00, khách trả 5 chiếc từ DL-82:

- Hàng thuộc SO-08, delivery DL-82 và lot L8.
- Nhập lại tại A02 trong kiện mới HU-RT08.
- Hàng trả lại đủ điều kiện bán.
- Đơn giá bán ban đầu 160.000 đồng/chiếc.
- Giá trị giảm công nợ: 5 × 160.000 = 800.000 đồng.

RT-08 phải tham chiếu DL-82 và AR-08. Không cho phép tạo return từ một delivery không liên quan hoặc vượt số lượng đã giao trừ các lần trả trước.

### 9.2. Kiểm tra trạng thái và chất lượng hàng trả

Luồng tham chiếu:

~~~text
Return Requested -> Approved -> Received -> Inspected -> Restocked/Blocked -> Credit Approved -> Credit Posted
~~~

Vì hàng trong ca chính đủ điều kiện bán, 5 chiếc được nhập vào tồn khả dụng trong HU-RT08 tại A02. Nếu hàng hỏng hoặc chờ kiểm, phải dùng nhánh thử riêng với stock status phù hợp, không nhập ngay vào unrestricted stock.

### 9.3. Phát hành credit note CM-08

CM-08 giảm AR 800.000 đồng:

| Nội dung | Giá trị |
|---|---:|
| Hóa đơn gốc | AR-08 |
| Delivery nguồn của hàng trả | DL-82 |
| Số lượng trả | 5 chiếc |
| Đơn giá | 160.000 |
| Credit note | CM-08 |
| Giá trị giảm | 800.000 VND |

Credit note phải điều chỉnh đúng customer, invoice, item, quantity, revenue và AR. Không tạo một invoice âm không có tham chiếu nếu ERP có quy trình credit note chuyên biệt. Không giảm AR hai lần khi cả return receipt và credit note được ghi nhận.

### 9.4. Replay RT-08 phải idempotent

Yêu cầu RT-08 được gửi lại giữ nguyên mã. Kết quả cần chứng minh:

- Một return order RT-08.
- Một receipt/return movement cho 5 chiếc.
- Một kiện HU-RT08.
- Một credit note CM-08 trị giá 800.000.
- Không có lần giảm AR thứ hai.
- Không có lần tăng tồn thứ hai.

Hai lần nhận thông điệp có thể tạo hai integration log, nhưng chỉ một nghiệp vụ trả hàng. Nếu cùng RT-08 nhưng payload khác, đưa vào exception; không âm thầm ghi đè số lượng hoặc delivery reference.

### 9.5. Giới hạn số lượng trả

Số lượng có thể trả phải tính:

\[
\text{Returnable quantity} =
\text{Delivered quantity} - \text{Previously accepted returns}
\]

Không cho trả quá số lượng đã giao, kể cả khi một request bị gửi lại. Khi có nhiều return requests cho cùng delivery, phải kiểm tra tổng số lượng đã duyệt/đã nhận.

## 10. Kiểm thử cước giao hàng và thời gian giao nhận

### 10.1. Tính cước theo từng chuyến

Mỗi chuyến có trọng lượng bằng số chiếc thực giao vì mỗi chiếc nặng 1 kg. Công thức:

\[
\text{Cước trước phụ phí} = 200.000 + 8.000 \times \text{kg thực giao}
\]

Phụ phí 50.000 đồng tính một lần cho mỗi chuyến.

| Chuyến | Kg thực giao | Cước trước phụ phí | Phụ phí | Tổng |
|---|---:|---:|---:|---:|
| FO-81 | 50 | 600.000 | 50.000 | 650.000 |
| FO-82 | 25 | 400.000 | 50.000 | 450.000 |
| **Tổng** | **75** | **1.000.000** | **100.000** | **1.100.000** |

VC-02 yêu cầu 1.150.000 vì lặp một phụ phí. Chỉ chấp nhận 1.100.000 sau điều chỉnh. Hệ thống cần phát hiện phụ phí lặp và không cộng thêm 50.000 vào chi phí bán hàng.

### 10.2. Tách cước mua và cước bán

- IN-08: cước mua 1.000.000, phân bổ vào giá vốn tồn kho theo số lượng.
- FO-81/FO-82: cước giao khách 1.100.000, ghi riêng vào chi phí bán hàng.

Không cộng FO-81/FO-82 vào giá nhập HH-08; cũng không phân bổ IN-08 thành chi phí giao khách. Hai loại cước có mục đích, vendor và tài khoản khác nhau.

### 10.3. Kiểm tra SLA giao nhận

Quy tắc tính:

\[
\text{Độ lệch giao hàng} = \text{Giờ khách nhận thực tế} - \text{Giờ hẹn đã được duyệt gần nhất}
\]

Số dương là trễ, số âm là sớm. Mốc ERP nhận phiếu xuất dùng để đo độ trễ ghi nhận dữ liệu, không dùng làm giờ khách nhận.

| Chuyến | Xuất kho | Hẹn đầu | Hẹn đã duyệt | Khách nhận | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| FO-81 | 10/06 08:00 | 10/06 10:00 | 10/06 10:00 | 10/06 09:50 | 10/06 08:05 |
| FO-82 | 11/06 08:30 | 10/06 11:00 | 11/06 11:00 | 11/06 11:20 | 12/06 07:30 |

Khách duyệt dời lịch FO-82 vào 09:00 ngày 10/06. Kết quả:

- FO-81 đến sớm 10 phút so với lịch đã duyệt.
- FO-82 trễ 20 phút so với lịch mới.
- FO-82 trễ 24 giờ 20 phút so với lịch gốc, nhưng KPI vận hành dùng lịch đã duyệt gần nhất.
- Phiếu xuất DL-82 đến ERP sau 23 giờ. Đây là độ trễ ghi nhận/interface, không phải độ trễ giao hàng.

DL-82 của kho thuê ngoài đến ERP ngày 12/06, trước khi RT-08 được nhận lúc 10:00. Khi đồng bộ, dùng ngày xuất thực tế 11/06 và khóa DL-82 để khớp FO-82. Không tạo delivery hoặc freight order mới chỉ vì phiếu xuất được gửi đến muộn. Kiểm thử cần phân biệt event time 11/06 với ingestion time 12/06, đồng thời xác nhận một shipment duy nhất.

Kiểm thử phải giữ lịch hẹn gốc, lịch hẹn đã duyệt, người duyệt, timestamp thay đổi và giờ khách nhận để có thể tính cả hiệu suất thực tế lẫn tác động của việc đổi lịch.

## 11. Thu tiền và đối chiếu công nợ khách hàng

Ngày 20/06, RC-08 nhận 8.000.000 đồng, tham chiếu AR-08. Số dư phải thu:

\[
12.000.000 - 800.000 - 8.000.000 = 3.200.000\ \text{VND}
\]

Kiểm thử phải chứng minh:

- RC-08 gắn đúng KH-08 và AR-08.
- Credit note CM-08 đã được apply một lần.
- Receipt 8.000.000 được apply một lần.
- AR còn mở 3.200.000.
- Không ghi nhận receipt trước khi có bằng chứng thu tiền theo policy.
- Không áp dụng khoản thu vào invoice khác chỉ vì số tiền tương tự.

## 12. Đối soát tồn kho, giá vốn và kết quả tài chính

### 12.1. Đối soát số lượng

Sau khi nhập 100 chiếc, giao 75 và nhận lại 5:

\[
100 - 75 + 5 = 30\ \text{chiếc}
\]

Chi tiết cuối kỳ:

| Vị trí/kiện | Số lượng |
|---|---:|
| A01 / HU-81 | 10 |
| A02 / HU-82 | 15 |
| A02 / HU-RT08 | 5 |
| **Tổng** | **30** |

Kiểm tra theo item, lot L8, warehouse, location, HU và stock status. Không chỉ đối chiếu tổng 30 chiếc; 5 chiếc trả lại phải còn truy được về RT-08 và kiện HU-RT08.

### 12.2. Giá trị tồn và COGS

Giá vốn sau phân bổ IN-08 là 110.000 đồng/chiếc:

- Tồn cuối kỳ: 30 × 110.000 = 3.300.000.
- Giá vốn 75 chiếc xuất ban đầu: 75 × 110.000 = 8.250.000.
- Đảo giá vốn 5 chiếc trả lại: 5 × 110.000 = 550.000.
- COGS thuần: 8.250.000 - 550.000 = 7.700.000.

Hàng trả lại phải tăng lại inventory và giảm COGS theo đúng giá vốn lịch sử của hàng đã xuất, không dùng đơn giá bán 160.000 để định giá tồn kho.

### 12.3. Doanh thu và lãi gộp

- Doanh thu trước trả hàng: 12.000.000.
- Giảm doanh thu qua CM-08: 800.000.
- Doanh thu thuần: 11.200.000.
- COGS thuần: 7.700.000.
- Lãi gộp: 3.500.000.
- Chi phí giao hàng: 1.100.000.
- Kết quả sau cước bán hàng trong ca: 2.400.000.

### 12.4. Công nợ cuối kỳ

- Phải thu KH-08: 3.200.000.
- Phải trả NCC-08: 0.
- Phải trả VC-01 (cước mua): 0.
- Phải trả VC-02 (cước giao khách): 1.100.000, chưa thanh toán.

Các số dư này là kết quả kiểm soát của ca chính, không phải giá trị có thể suy ra từ một chứng từ đơn lẻ.

## 13. Kiểm thử chi phí vận tải và đối soát cuối kỳ

### 13.1. Xác nhận hóa đơn VC-02

Đối chiếu hóa đơn vận tải với hai freight orders:

- FO-81: 650.000.
- FO-82: 450.000.
- Tổng được chấp nhận: 1.100.000.
- Số nhà vận tải yêu cầu: 1.150.000.
- Chênh lệch bị loại: 50.000 do lặp phụ phí một lần.

Kiểm thử phải lưu bảng tính cước, trọng lượng thực giao, quy tắc phụ phí, invoice của VC-02 và phê duyệt điều chỉnh. Không chỉ sửa số tiền invoice mà bỏ mất yêu cầu ban đầu 1.150.000.

### 13.2. Hạch toán đúng bản chất

IN-08 là cước mua được phân bổ vào giá vốn HH-08. VC-02 là cước giao khách, hạch toán vào chi phí bán hàng. Hai khoản không được gộp vào cùng một loại landed cost. VC-02 chưa được thanh toán nên phải còn AP 1.100.000 tại cuối kỳ.

### 13.3. Bảng đối soát ca chính

| Chỉ tiêu | Kết quả mong đợi |
|---|---:|
| PO-08 ordered | 100 chiếc |
| GR-81 + GR-82 received | 60 + 40 = 100 chiếc |
| IV-81 + IV-82 | 6.000.000 + 4.000.000 = 10.000.000 |
| IN-08 purchase freight | 1.000.000 |
| SO-08 ordered/sold | 75 chiếc / 12.000.000 |
| DL-81 + DL-82 shipped | 50 + 25 = 75 chiếc |
| RT-08 returned | 5 chiếc |
| CM-08 | 800.000 |
| RC-08 | 8.000.000 |
| Ending inventory | 30 chiếc / 3.300.000 |
| Net COGS | 7.700.000 |
| Net revenue | 11.200.000 |
| Gross profit | 3.500.000 |
| Selling freight | 1.100.000 |
| Result after selling freight | 2.400.000 |
| Ending AR KH-08 | 3.200.000 |
| Ending AP VC-02 | 1.100.000 |

### 13.4. Kiểm tra phương trình cân đối giản lược

Theo dữ liệu kiểm soát cuối kỳ của ca:

- Tiền cuối kỳ: 17.000.000.
- Phải thu: 3.200.000.
- Hàng tồn: 3.300.000.
- Phải trả VC-02: 1.100.000.
- Vốn đầu kỳ: 20.000.000.
- Kết quả kỳ này sau cước giao bán: 2.400.000.

Tổng tài sản:

\[
17.000.000 + 3.200.000 + 3.300.000 = 23.500.000
\]

Nguồn vốn và kết quả:

\[
1.100.000 + 20.000.000 + 2.400.000 = 23.500.000
\]

Hai bên bằng 23.500.000. Đây là phép kiểm tra tổng hợp; vẫn cần đối chiếu từng chứng từ, partner, lot, vị trí và trạng thái.

## 14. Các nhánh kiểm thử độc lập

Các nhánh dưới đây phải dùng bản sao dữ liệu và reset về trạng thái đầu nhánh sau mỗi phép thử. Không cộng kết quả của chúng vào ca chính ở các mục 3–13.

### 14.1. Nhánh giao thiếu

Yêu cầu giao 25 chiếc nhưng kho chỉ pick/ship được 23:

- Delivery ghi nhận 23 chiếc thực giao.
- 2 chiếc còn lại giữ open/backorder trên SO.
- Không lập invoice cho 25 chiếc nếu policy lập theo hàng thực giao.
- Không giảm tồn 25 khi chỉ có 23 chiếc thực xuất.
- Khi hàng còn lại được giao sau, tạo delivery mới liên kết cùng SO.

Kiểm tra tồn khả dụng, open quantity, invoice quantity, freight weight và trạng thái hoàn tất đơn. Không tự đóng SO chỉ vì shipment đầu tiên đã được xác nhận.

### 14.2. Nhánh khách giảm số lượng sau khi pick

Kho đã pick 25 chiếc nhưng khách giảm đơn xuống 20 trước khi xuất:

- Giữ log pick ban đầu 25.
- Trả 5 chiếc chưa xuất về đúng vị trí A02.
- Tồn khả dụng tăng lại 5 sau khi xác nhận put-away.
- Delivery/packing list cuối chỉ xuất 20.
- Invoice chỉ tính 20 theo policy.
- Không tạo return từ khách vì 5 chiếc chưa rời kho.

Phân biệt rõ pick reversal với customer return; hai nghiệp vụ có chứng từ và tác động kế toán khác nhau.

### 14.3. Nhánh tách stock đạt và stock chờ kiểm

Đặt lại dữ liệu rồi tách HU-82 thành:

- 35 chiếc đạt.
- 5 chiếc chờ kiểm.
- Tổng tồn vật lý vẫn là 40.

Kiểm thử phải cho thấy 5 chiếc quality inspection không được cấp cho SO nếu policy không cho phép; tổng tồn vật lý vẫn 40 nhưng available stock chỉ tính 35. Khi QA release hoặc reject, trạng thái và vị trí thay đổi theo quyết định có audit.

### 14.4. Nhánh partial pick

Nếu chỉ lấy được 23 trong yêu cầu 25, còn 2 chiếc mở. Kiểm tra:

- Picked quantity = 23.
- Open pick quantity = 2.
- Không xác nhận shipment 25.
- Không phát sinh goods issue cho 2 chiếc chưa lấy.
- Báo cáo backorder và task tiếp tục xử lý đúng.

### 14.5. Nhánh tải trọng xe

Hai đơn độc lập trên cùng tuyến có tải 30 kg và 25 kg; tổng 55 kg vượt tải tối đa 50 kg. Một xe không được nhận cả hai đơn. Nếu nhà vận tải từ chối chuyến thứ hai, giữ 25 kg ở trạng thái chờ phân công và cập nhật giờ dự kiến. Không sửa trọng lượng hoặc bỏ đơn khỏi manifest để vượt validation.

### 14.6. Nhánh kiểm kê khi tác vụ đang mở

Nếu kiểm kê bắt đầu khi tác vụ kho còn mở:

- Chốt giờ snapshot.
- Liệt kê pick/put-away/transfer đang pending.
- Khóa hoặc kiểm soát movement trong cửa sổ kiểm kê.
- Hoàn tất đối chiếu event trước khi duyệt variance.
- Không điều chỉnh số lượng vật lý chỉ để khớp sổ khi giao dịch còn đang di chuyển.

### 14.7. Nhánh tín dụng và cạnh tranh tồn cuối

Các thử nghiệm credit hold hoặc hai kênh cùng đặt chiếc hàng cuối là nhánh độc lập. Ví dụ, nếu hạn mức KH-08 là 13.000.000, dư nợ cũ 2.000.000 và SO-CR08 trị giá 12.000.000 thì tổng dự kiến 14.000.000, vượt 1.000.000. Chặn giao và không cho nhân viên bán hàng tự gỡ. Chỉ sau khi đối chiếu khoản trả nợ 1.500.000 và trưởng tín dụng duyệt REL-08, tổng sử dụng mới là 12.500.000, còn 500.000.

Trong thử nghiệm bán chiếc cuối, POS-08 và WEB-08 cùng yêu cầu một chiếc lúc 09:00. Chỉ đơn thắng được giữ chỗ trước; đơn còn lại chờ bổ sung, chưa giao hoặc thu tiền. Gửi lại cùng yêu cầu giữ chỗ không tạo reservation thứ hai. Chạy lại từ đầu để thử trường hợp WEB-08 thắng; không dùng cả hai nhánh cùng lúc trong một kết quả kiểm thử.

## 15. Ma trận kiểm thử liên phòng ban

| Test ID | Luồng/tình huống | Kết quả cần chứng minh |
|---|---|---|
| CFT-01 | PR-08/PO-08 được duyệt | 100 chiếc, 10.000.000, đúng NCC-08 |
| CFT-02 | GR-81 nhận 60 | Open quantity còn 40; IV-81 6.000.000 match GR |
| CFT-03 | HOLD-08 đình chỉ mua mới | Chặn PO mới, giữ PO-08 cũ 40 chiếc |
| CFT-04 | Tiếp tục PO cũ sau phê duyệt | GR-82 nhận đúng 40; tổng nhận 100 |
| CFT-05 | Vendor NCC-88 trùng DK08, bank khác | Không tự tạo/đổi beneficiary; cần xác minh độc lập |
| CFT-06 | Payment hold của NCC-08 | Không tự gỡ; dùng tài khoản cũ đã xác minh sau 16/06 |
| CFT-07 | IN-08 phân bổ cước mua | 1.000.000/100 = 10.000 mỗi chiếc |
| CFT-08 | SO-08 75 chiếc | Amount 12.000.000, trong hạn mức 13.000.000 |
| CFT-09 | DL-81 giao 50 | Giảm tồn đúng A01/HU-81 |
| CFT-10 | DL-82 giao 25 | Giảm tồn đúng A02/HU-82 |
| CFT-11 | Máy quét gửi lại DL-82 | Không xuất lần hai |
| CFT-12 | AR-08 lập sau hai delivery | Một invoice 12.000.000 liên kết DL-81 và DL-82 |
| CFT-13 | RT-08 trả 5 từ DL-82 | Nhập HU-RT08/A02, đúng lot L8 |
| CFT-14 | CM-08 điều chỉnh | Credit note 800.000 tham chiếu AR-08/RT-08 |
| CFT-15 | Gửi lại RT-08 cùng ID | Không tạo receipt, tồn hoặc credit note lần hai |
| CFT-16 | RC-08 thu 8.000.000 | AR còn 3.200.000 |
| CFT-17 | FO-81/FO-82 tính cước | 650.000 và 450.000 |
| CFT-18 | VC-02 yêu cầu 1.150.000 | Chỉ nhận 1.100.000, loại phụ phí trùng 50.000 |
| CFT-19 | Thời gian giao nhận FO-81/FO-82 | Tính đúng theo lịch đã duyệt; tách độ trễ interface |
| CFT-20 | Đối soát cuối kỳ | Tồn 30/3.3m, COGS 7.7m, AR 3.2m, AP VC-02 1.1m |
| CFT-21 | Nhánh giao thiếu 23/25 | 2 chiếc còn open; invoice không vượt quantity thực giao |
| CFT-22 | Nhánh giảm đơn sau pick 25 xuống 20 | 5 chiếc put-away lại; không tạo customer return |
| CFT-23 | Nhánh HU-82 35 đạt/5 chờ kiểm | Physical 40, available 35 |
| CFT-24 | Nhánh xe 30+25 kg | Chặn vượt tải 50 kg, giữ chuyến chờ |

## 16. Thực thi SIT/UAT và quản lý lỗi

### 16.1. Chuẩn bị trước khi chạy

- Xác nhận môi trường, phiên bản, pháp nhân, timezone và cutoff.
- Nạp master data cho vendor, customer, item, warehouse, carrier và tài khoản.
- Xác nhận role và người phê duyệt.
- Chuẩn bị source IDs, document IDs, lot, HU, location và test data.
- Chụp baseline tồn kho, AR/AP, GL và trạng thái đơn.
- Xác nhận integration endpoints, queue, scheduler và retry policy.
- Gắn test run ID cho từng kịch bản.

### 16.2. Chạy theo thứ tự phụ thuộc

1. Kiểm tra master data và vendor hold.
2. Tạo PR/PO và phê duyệt.
3. Nhận hàng theo từng đợt, match invoice.
4. Phân bổ cước mua và xác nhận valuation.
5. Tạo SO, kiểm tra credit/availability.
6. Pick, ship và xác nhận từng delivery.
7. Lập invoice theo delivery.
8. Tiếp nhận return, kiểm tra chất lượng và nhập lại kho.
9. Phát hành credit note và cập nhật AR.
10. Import receipt và đối chiếu công nợ.
11. Đối chiếu vận tải, chi phí, tồn kho, COGS và GL.

Nếu bước trước chưa đạt, không tiếp tục bước sau bằng cách sửa trực tiếp dữ liệu để test chạy qua. Ghi defect, reset hoặc khôi phục dữ liệu rồi chạy lại theo quy trình.

### 16.3. Bằng chứng cho mỗi test case

Lưu tối thiểu:

- Test ID, test run ID, môi trường và phiên bản.
- Người thực hiện, người kiểm tra và thời gian.
- Input data và trạng thái trước khi chạy.
- Source/target document IDs.
- Expected result và actual result.
- Screenshot, API payload/response hoặc system log phù hợp.
- Số lượng, amount, currency, lot, location và status.
- Defect ID, severity, owner và retest result.

### 16.4. Phân loại defect

- **Critical:** ghi nhận sai tiền/tồn, giao hoặc thanh toán trùng, mất dữ liệu, sai đối tác/pháp nhân.
- **High:** sai workflow/phê duyệt, không chặn được giao dịch vượt quyền hoặc sai quantity/credit note.
- **Medium:** sai báo cáo, SLA hoặc trạng thái không chặn được nghiệp vụ nhưng ảnh hưởng kiểm soát.
- **Low:** lỗi hiển thị hoặc tiện ích không ảnh hưởng kết quả và có workaround được duyệt.

Mức độ cuối cùng theo tiêu chuẩn dự án. Lỗi critical/high liên quan số dư, tồn kho, quyền hoặc duplicate phải được xử lý trước go-live theo tiêu chí đã thống nhất.

## 17. Điều kiện nghiệm thu và trách nhiệm ký xác nhận

### 17.1. Điều kiện pass cho một test case

Một test case chỉ được đánh dấu Pass khi:

- Preconditions và test data đúng.
- Giao dịch thực hiện qua đúng workflow và vai trò.
- Expected result khớp actual result ở cả chứng từ và trạng thái.
- Không phát sinh side effect ngoài dự kiến.
- Các hệ thống liên quan đã nhận dữ liệu trong SLA.
- Số lượng, giá trị, partner, lot/location và tham chiếu khớp.
- Bằng chứng đầy đủ, có thể tái lập.
- Reviewer độc lập xác nhận.

Nếu kết quả đúng chỉ vì người kiểm thử sửa trực tiếp database hoặc bỏ qua workflow, test không đạt.

### 17.2. Điều kiện pass cho end-to-end scenario

Ca chính TM-08 đạt khi:

1. PO-08 nhận đúng 100 chiếc qua hai lần GR.
2. IV-81/IV-82 match đúng lượng đã nhận; HOLD-08 không cho mua mới nhưng không làm mất phần PO cũ đã được duyệt tiếp tục.
3. IN-08 phân bổ 1.000.000 cho cả 100 chiếc.
4. SO-08 giao đủ 75 chiếc qua DL-81/DL-82 và không xuất trùng khi replay.
5. AR-08 lập một lần cho 75 chiếc, tổng 12.000.000.
6. RT-08 nhận lại đúng 5 chiếc từ DL-82, đúng lot/kiện/vị trí.
7. CM-08 giảm AR 800.000 đúng một lần.
8. RC-08 giảm AR 8.000.000 đúng một lần.
9. Cước vận tải được chấp nhận 1.100.000; phụ phí lặp 50.000 bị loại.
10. Tồn cuối 30 chiếc/3.300.000; COGS 7.700.000; doanh thu thuần 11.200.000; AR 3.200.000; AP VC-02 1.100.000.
11. GL, subledger, báo cáo kho và báo cáo bán hàng khớp hoặc có reconciling item được duyệt.

### 17.3. RACI và chữ ký

| Đầu ra | Responsible (thực hiện) | Accountable (chịu trách nhiệm) | Reviewer/Consulted |
|---|---|---|---|
| PO/GR và vendor hold | Buyer, Warehouse | Procurement Manager | Master Data, AP |
| Invoice mua và landed cost | AP Clerk, Cost Accountant | AP/Finance Manager | Procurement, Inventory |
| SO/delivery | Sales, Warehouse, Carrier | Sales/Operations Manager | Credit Controller |
| Return/quality inspection | Customer Service, Warehouse, QA | Operations Manager | AR, Sales |
| Credit note/AR | AR Clerk | Finance Manager | Sales/Customer Service |
| Freight invoice | Logistics/AP | Finance Manager | Carrier owner |
| Inventory/COGS/GL close | Inventory Accountant, GL Accountant | Financial Controller | Warehouse, Sales |
| SIT/UAT sign-off | Test lead và process testers | Project/Business Owner | IT, Security, Finance |

Người thực hiện không tự ký thay người chịu trách nhiệm hoặc reviewer độc lập. Chữ ký phải tham chiếu test run, evidence package và defect còn mở.

### 17.4. Go/no-go

Chỉ đề xuất go-live khi:

- Không còn defect critical/high chưa có quyết định xử lý được phê duyệt.
- Các luồng mua, nhận, bán, giao, trả, credit note, thu tiền và đối soát đã đạt.
- Replay/duplicate được kiểm soát.
- Tồn kho và công nợ khớp.
- Quyền, workflow và audit trail được kiểm thử.
- Người dùng chủ chốt đã hoàn thành UAT.
- Runbook, owner và hỗ trợ hypercare sẵn sàng.

Defect medium/low còn mở phải có workaround, owner, hạn xử lý và người chấp thuận rủi ro. Không coi việc hoàn thành số lượng test case là đủ nếu các kiểm soát trọng yếu chưa đạt.

## 18. Bài tập tự thực hành

**Tình huống:** TM01, kho K01, tháng 06/2026, VND, cutoff 23:59 ngày 30/06. Tồn đầu, AR và AP đầu kỳ bằng 0. Hàng HH-08 giá mua 100.000 đồng/chiếc, mỗi chiếc 1 kg, hàng trả lại đủ điều kiện bán. Thuế, chiết khấu và FX bằng 0.

PO-08 đặt 100 chiếc, tổng 10.000.000. GR-81/IV-81 nhận 60 chiếc, 6.000.000 ngày 04/06; GR-82/IV-82 nhận 40 chiếc, 4.000.000 ngày 07/06. HOLD-08 ngày 05/06 chặn mua mới nhưng trưởng mua cho nhận nốt 40 chiếc PO cũ. Thanh toán bị khóa đến khi kiểm soát viên xác minh tài khoản qua đầu mối đã đăng ký ngày 16/06.

IN-08 là cước mua 1.000.000 phân bổ cho cả 100 chiếc. SO-08 bán 75 chiếc cho KH-08 với giá 160.000/chiếc, tổng 12.000.000; hạn mức trước bán còn 13.000.000. DL-81 giao 50 chiếc từ A01/HU-81 ngày 10/06; DL-82 giao 25 chiếc từ A02/HU-82 ngày 11/06. Máy quét gửi lại cùng tác vụ DL-82. AR-08 lập một hóa đơn 12.000.000 cho cả hai lần giao ngày 12/06 lúc 08:00.

Ngày 12/06 lúc 10:00, khách trả 5 chiếc từ DL-82, lô L8, nhập lại A02 trong kiện HU-RT08. Hàng đủ điều kiện bán. RT-08 được gửi lại cùng mã. CM-08 giảm AR 800.000. Ngày 20/06, RC-08 thu 8.000.000, tham chiếu AR-08.

IN-08 là cước mua riêng. Cước giao khách FO-81/FO-82 tính theo 200.000 + 8.000 đồng/kg thực giao, cộng phụ phí 50.000 một lần mỗi chuyến. FO-81 chở 50 kg, FO-82 chở 25 kg. VC-02 đòi 1.150.000 vì lặp phụ phí; chỉ chấp nhận 1.100.000 sau điều chỉnh, chưa thanh toán và hạch toán vào chi phí bán hàng.

**Yêu cầu:**

1. Vẽ luồng và xác định phòng ban chịu trách nhiệm ở mỗi điểm bàn giao.
2. Lập test case cho việc nhận 60+40, hold mua mới và tiếp tục PO cũ.
3. Xác định quantity và amount trên AR-08 sau hai lần giao.
4. Xác định số lượng, kiện, lot, vị trí và giá trị khi nhận RT-08.
5. Chứng minh replay DL-82 và RT-08 không tạo giao dịch lần hai.
6. Tính giá vốn đơn vị sau IN-08, tồn cuối, COGS, doanh thu thuần và AR cuối.
7. Tính cước FO-81/FO-82, xác định khoản phụ phí trùng và số AP còn mở.
8. Thiết kế ít nhất sáu test âm tính (negative tests) và bằng chứng cần lưu.
9. Xác định điều kiện để các owner ký UAT và đề xuất go/no-go.

### 18.1. Gợi ý tự đối chiếu

- Tổng GR: 60 + 40 = 100 chiếc; tổng IV-81/IV-82 = 10.000.000. HOLD-08 chặn đơn mua mới nhưng PO-08 cũ được nhận nốt 40 chiếc sau phê duyệt.
- IN-08 phân bổ: 1.000.000/100 = 10.000 đồng/chiếc; giá vốn đơn vị 110.000.
- SO-08: 75 × 160.000 = 12.000.000. DL-81 + DL-82 = 50 + 25 = 75.
- RT-08: 5 × 160.000 = 800.000; nhập lại A02/HU-RT08, giữ lô L8. CM-08 tham chiếu AR-08 và RT-08.
- Tồn cuối: 100 - 75 + 5 = 30 chiếc; A01/HU-81 10, A02/HU-82 15, A02/HU-RT08 5.
- Giá trị tồn: 30 × 110.000 = 3.300.000. COGS thuần: (75 - 5) × 110.000 = 7.700.000.
- Doanh thu thuần: 12.000.000 - 800.000 = 11.200.000. Lãi gộp 3.500.000; sau cước giao bán 1.100.000 còn 2.400.000.
- AR cuối: 12.000.000 - 800.000 - 8.000.000 = 3.200.000.
- FO-81: 600.000 trước phụ phí + 50.000 = 650.000. FO-82: 400.000 + 50.000 = 450.000. Tổng 1.100.000; loại phụ phí lặp 50.000 trong yêu cầu 1.150.000.
- Negative tests có thể gồm: nhận GR vượt PO; tạo PO mới khi HOLD-08; invoice vượt quantity nhận; replay DL-82; trả vượt số đã giao; replay RT-08; credit note không tham chiếu invoice; nhập hàng trả vào sai lot/location; cộng phụ phí hai lần; apply RC-08 hai lần.

## 19. Checklist nghiệm thu kiểm thử liên phòng ban

### Chuẩn bị và kiểm soát dữ liệu

- [ ] Phạm vi, môi trường, version, timezone và cutoff được xác nhận.
- [ ] Test data, master data, role, người duyệt và trạng thái baseline đầy đủ.
- [ ] Mỗi kịch bản có test ID/run ID và source/target document IDs.
- [ ] Ca chính và nhánh độc lập có snapshot/reset riêng.
- [ ] Có tiêu chí expected result cho số lượng, giá trị, trạng thái và tham chiếu.

### Mua hàng, kho và AP

- [ ] PO-08 có 100 chiếc, tổng 10.000.000.
- [ ] GR-81 nhận 60 và GR-82 nhận 40; tổng nhận không vượt 100.
- [ ] HOLD-08 chặn mua mới nhưng không xóa PO cũ đã được duyệt tiếp tục.
- [ ] NCC-88 trùng DK08 không được tự động tạo/đổi bank details.
- [ ] IV-81/IV-82 match đúng GR và số lượng.
- [ ] IN-08 1.000.000 được phân bổ đều cho 100 chiếc.

### Bán hàng, giao nhận và trả hàng

- [ ] SO-08 đúng KH-08, 75 chiếc và 12.000.000.
- [ ] DL-81/DL-82 giao 50+25 đúng kho/kiện.
- [ ] Replay DL-82 không trừ tồn lần hai.
- [ ] AR-08 lập một lần cho hai delivery.
- [ ] RT-08 tham chiếu DL-82/AR-08, trả 5 chiếc đúng lot và HU.
- [ ] Replay RT-08 không tạo return receipt hoặc CM-08 lần hai.
- [ ] CM-08 giảm AR 800.000 đúng một lần.
- [ ] RC-08 8.000.000 được apply đúng AR-08.

### Vận tải, tài chính và báo cáo

- [ ] Cước mua 1.000.000 và cước bán 1.100.000 được phân loại riêng.
- [ ] VC-02 được điều chỉnh từ 1.150.000 xuống 1.100.000, loại phụ phí trùng.
- [ ] KPI giao hàng dùng giờ hẹn đã duyệt và giờ khách nhận.
- [ ] Tồn cuối 30 chiếc/3.300.000, COGS 7.700.000.
- [ ] Doanh thu thuần 11.200.000, lãi gộp 3.500.000, kết quả sau cước bán 2.400.000.
- [ ] AR KH-08 còn 3.200.000; AP VC-02 còn 1.100.000.
- [ ] GL, subledger, kho, vận tải và báo cáo bán hàng khớp hoặc có exception được duyệt.

### SIT/UAT và bàn giao

- [ ] Có positive và negative tests cho các điểm bàn giao.
- [ ] Có test replay, duplicate, partial delivery, return và invoice adjustment.
- [ ] Có evidence, log, defect owner và retest result.
- [ ] Không còn lỗi critical/high chưa được xử lý hoặc chấp thuận theo quy trình.
- [ ] Process owner, Finance, Warehouse, Sales, Procurement và Project Owner ký đúng phạm vi.
- [ ] Runbook, owner và hypercare monitoring sẵn sàng.

**Kết quả cần đạt** là mỗi lần giao, nhận, trả, xuất hóa đơn và điều chỉnh công nợ đều liên kết đúng chứng từ gốc, số lượng và giá trị; giao nhiều đợt không gây hóa đơn hoặc xuất kho trùng; hàng trả được đưa về đúng trạng thái và vị trí; credit note phản ánh đúng nghĩa vụ; các hệ thống và phòng ban có thể đối chiếu cùng một chuỗi sự kiện trước khi nghiệm thu.
