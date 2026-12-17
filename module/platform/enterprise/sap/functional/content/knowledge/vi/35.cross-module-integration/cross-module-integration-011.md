# Đối chiếu chi phí lệnh, giá vốn xuất kho và billing theo dòng đơn bán trong quy trình Make-to-Order

## 1. Mục tiêu và ranh giới đối chiếu

Trong Make-to-Order (MTO), tổng tiền toàn đơn có thể khớp mà từng dòng vẫn sai. Một dòng có thể nhận nhầm chi phí của dòng khác; một lần giao hàng có thể bị tính giá vốn hai lần; hóa đơn có thể tồn tại ở SD nhưng chưa chuyển sang kế toán. Vì vậy, đơn vị kiểm tra của bài là **số đơn bán + số dòng**, không chỉ mã khách hàng hoặc mã vật tư.

Sau bài học, người học có thể:

- Nối một dòng đơn bán với lệnh sản xuất, tồn dành riêng, chứng từ nhập, chứng từ xuất và dòng billing.
- Phân biệt chi phí phát sinh trên lệnh, giá trị nhập thành phẩm, giá vốn của phần đã giao và doanh thu đã ghi sổ.
- Đối chiếu giao từng phần mà không lấy hàng hoặc chi phí của dòng khác để bù thiếu.
- Giải thích ảnh hưởng của thay đổi cấu hình sản phẩm lên lãi gộp, không cộng lại chi phí đã chuyển vào giá vốn.
- Lập hồ sơ chênh lệch có chứng từ nguồn, mốc thời gian và chủ sở hữu xử lý.

Bài thuộc phạm vi SAP Functional: nối nghiệp vụ SD, PP, MM, FI và CO bằng bằng chứng. Không yêu cầu sửa bảng dữ liệu, viết chương trình cập nhật hoặc thao tác trên hệ thống sản xuất.

## 2. Chọn mô hình SAP trước khi tính

### 2.1. Mô hình dùng cho bài thực hành

Bài chọn **tồn theo đơn bán có định giá riêng**: mỗi phần tồn gắn với một số đơn và một dòng; chi phí sản xuất được tập hợp trên lệnh sản xuất. Khi chuẩn bị thực hành, ghi lại phiên bản SAP, chiến lược MTO, requirements type/class, chế độ định giá tồn và cơ chế kế toán sản xuất mà hệ thống thử thực sự hỗ trợ.

Tài liệu SAP mô tả MTO dùng valuated sales order stock, tập hợp chi phí trên manufacturing order và quản lý WIP, chênh lệch tại cấp lệnh. Với định giá riêng theo đơn, chỉ báo định giá liên quan là M. Đây là căn cứ chọn mô hình, không phải chỉ thị nhập cứng một requirements class cho mọi hệ thống. [SAP Help: Make-to-Order](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/1427c273802f4052a64933db7d7bdf9a.html?version=2608.500).

Trong bộ số liệu này, giá trị nhập/xuất mẫu được giả định bằng chi phí cuối mỗi bộ: dòng 10 là 100.000 đồng, dòng 20 là 80.000 đồng. Không có phế, thuế hoặc chênh lệch giá. **Đây là giả định kiểm thử**, không phải khẳng định SAP luôn xuất kho theo chi phí thực tế cuối cùng của lệnh.

Nếu môi trường thử xuất theo giá chuẩn khác các mức trên, phải ghi riêng giá trị sổ sách, chênh lệch và bước xử lý được cấu hình. Không sửa số đối chiếu để che khác biệt, cũng không tự phát sinh bút toán điều chỉnh khi bài chưa cung cấp chính sách và dữ liệu.

### 2.2. Những đối tượng dễ bị nhầm

| Khái niệm | Vai trò trong mô hình bài | Không được suy diễn |
|---|---|---|
| Dòng SO-M6/10 hoặc SO-M6/20 | Khóa nhu cầu, tồn dành riêng và đối chiếu lợi nhuận | Cùng đơn nên có thể tự động đổi hàng cho nhau |
| MO-M10 hoặc MO-M20 | Lệnh sản xuất tập hợp chi phí của dòng tương ứng | Mọi khoản chi trên lệnh đã là chi phí của hàng bán |
| Tồn theo dòng đơn | Thành phẩm đã nhập nhưng chưa xuất cho dòng đó | Toàn bộ nhu cầu chưa giao đều đã có hàng trong kho |
| Giá vốn | Giá trị của phần đã xuất bán trong phạm vi mẫu | Cộng thêm toàn bộ chi phí lệnh một lần nữa |
| Billing | Chứng từ tính tiền; cần kiểm tra trạng thái chuyển FI | Có số hóa đơn là doanh thu đã ghi sổ |
| Đối tượng nhận khi settlement | Đích xử lý số dư theo quy tắc thực tế của lệnh | Luôn là dòng đơn, bất kể mô hình CO |

Không đồng nhất khóa phân tích SO/item với đối tượng CO mang chi phí. Trong một cấu hình khác, dòng đơn có thể mang chi phí và doanh thu; SAP có tài liệu riêng cho mô hình đó. Bài không trộn cách xử lý của hai mô hình. [SAP Help: Sales Order Items That Carry Costs and Revenues](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/3833ba538c95b54ce10000000a174cb4.html).

## 3. Dữ kiện thực hành: nhánh lắp ráp theo đơn bán

Đây là nhánh độc lập của tình huống NM-06, tại nhà máy NM01, tháng 06/2026, giờ Việt Nam. Chỉ dùng SO-M6 của KH-M. Không đưa số lượng hoặc chi phí của MO-06, lô TP-14/TP-16, mẻ ME-20 hoặc bảo trì PM-22 vào phép đối chiếu này.

Mọi số tiền dưới đây là đồng, không thuế. Hai dòng đều có sản lượng đạt, không phế. Ghi doanh thu khi giao và lập hóa đơn cùng ngày theo giả định bài tập; chưa có dữ kiện thanh toán của khách.

| Dòng đơn | Lệnh sản xuất | Số bộ đặt | Đơn giá bán | Chi phí ban đầu/bộ | Chi phí cuối/bộ |
|---|---|---:|---:|---:|---:|
| SO-M6/10 | MO-M10 | 10 | 150.000 | 90.000 | 100.000 |
| SO-M6/20 | MO-M20 | 5 | 140.000 | 80.000 | 80.000 |

Sau khi phát hành, khách duyệt bổ sung một linh kiện X trị giá 10.000 đồng cho từng bộ dòng 10; giá bán không đổi. Cần thêm 10 X, đã có 6; bốn X còn lại chỉ về ngày 25/06.

Khách đề nghị đưa hạn giao đủ từ 26/06 lên 24/06. Do thiếu X, hai bên chấp thuận giao dòng 10 thành hai đợt: 6 bộ ngày 24/06 và 4 bộ ngày 25/06. Dòng 20 đã đủ 5 bộ từ 23/06, giao hết ngày 25/06.

Điều kiện kiểm soát bắt buộc: thử lấy 4 bộ đang dành cho dòng 20 để hoàn tất dòng 10 vào 24/06 phải bị từ chối. Cần lưu bằng chứng dòng đơn nguồn, dòng đơn đích và phần tồn được phép xuất.

SO-M6, MO-M10 và MO-M20 là mã giả lập để học. Khi dùng sandbox SAP có số chứng từ thực tế khác, lập bảng ánh xạ; không sửa số liệu nghiệp vụ hoặc giả nhận các mã này đã tồn tại trong hệ thống.

## 4. Dựng chuỗi bằng chứng ở cấp dòng

### 4.1. Hai luồng cần nối, không được cộng dồn

```text
SO-M6/10 ── nhu cầu ──> MO-M10 ── nhập ──> tồn riêng SO-M6/10
                                            │
                                            └─ xuất 6 + 4 ─> giao hàng ─> billing ─> FI

SO-M6/20 ── nhu cầu ──> MO-M20 ── nhập ──> tồn riêng SO-M6/20
                                            │
                                            └─ xuất 5 ─────> giao hàng ─> billing ─> FI
```

Luồng sản xuất giải thích **chi phí hình thành sản phẩm**. Luồng bán hàng giải thích **phần sản phẩm đã ra khỏi tồn và được tính tiền**. Một đồng có thể được nhìn thấy ở nhiều báo cáo theo quá trình chuyển dịch; điều đó không biến nó thành nhiều đồng chi phí.

### 4.2. Bảng ánh xạ tối thiểu

| Mảnh bằng chứng | Trường phải lưu | Điều kiện nhận |
|---|---|---|
| Dòng đơn bán | Số đơn, item, khách, vật tư, lượng, giá, lịch giao đã duyệt | Phân biệt rõ 10 và 20 |
| Lệnh sản xuất | Số lệnh thực tế, tham chiếu SO/item, chi phí, sản lượng, trạng thái | MO-M10 chỉ gắn dòng 10; MO-M20 chỉ gắn dòng 20 |
| Nhập thành phẩm | Chứng từ/item, lệnh, SO/item, lượng, giá trị, ngày hạch toán | Nhập đúng phần tồn của dòng tương ứng |
| Tồn theo đơn | Nhà máy, vật tư, SO/item, loại tồn, lượng và giá trị | Không gộp hai dòng vì cùng khách hoặc cùng vật tư |
| Xuất giao khách | Delivery/item, chứng từ xuất/item, SO/item, lượng, giá trị, đảo/hủy nếu có | Chỉ tính xuất thực đã ghi sổ |
| Billing | Số/item, tham chiếu giao hàng/đơn, lượng, tiền thuần, trạng thái FI | Truy về đúng dòng đơn ban đầu |
| FI/CO | Năm, công ty, chứng từ/item, ledger, tiền tệ, tài khoản, tham chiếu | Cùng phạm vi trước khi so tổng |
| Quyết toán lệnh | Quy tắc, đích nhận, kỳ, chứng từ và số dư còn lại | Đích nhận thuộc đúng cấu hình của mô hình đang dùng |

SAP mô tả việc mang số đơn và dòng từ chứng từ tham chiếu sang goods movement của sales order stock. Vì thế, đối chiếu phải giữ cả hai phần khóa; mã vật tư đơn lẻ không thay thế được chúng. [SAP Help: Sales Order Stock](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/6362bd534f22b44ce10000000a174cb4.html).

### 4.3. Một dòng đơn có thể có nhiều dòng chứng từ

Dòng 10 giao hai đợt nên có thể có nhiều delivery/item, goods issue/item và billing/item. Một delivery cũng có thể được tách billing tùy cấu hình. Không giả định quan hệ một-một chỉ vì bộ số liệu nhỏ.

Khi lập bảng tính đối chiếu, tổng hợp lượng/tiền của từng nguồn về cấp SO/item trước, sau đó mới ghép các tổng. Giữ bảng ánh xạ chi tiết để mở lại chứng từ. Nếu ghép thẳng hai dòng xuất với hai dòng billing theo SO/item, kết quả có thể thành bốn dòng và nhân đôi cả giá vốn lẫn doanh thu.

Không xóa bản ghi trùng bằng số tiền. Hai giao dịch hợp lệ có thể cùng giá trị; khóa phân biệt phải dựa trên loại nguồn, số chứng từ, năm nếu áp dụng và item. Chứng từ đảo phải được nối với chứng từ gốc để tính giá trị ròng.

## 5. Mẫu đối chiếu số lượng theo thời điểm

### 5.1. Tách nhu cầu chưa giao khỏi tồn đã nhập

Với mỗi dòng, trong phạm vi nhánh không có trả hàng:

```text
Lượng còn phải giao = Lượng đặt đã duyệt − Lượng xuất giao ròng
Tồn thành phẩm của dòng = Tồn đầu + Nhập thành phẩm ròng − Xuất giao ròng
Lượng billing còn thiếu = Lượng đã giao cần tính tiền − Lượng billing ròng
```

Đây là ba phép đo khác nhau. Dòng 10 còn phải giao 4 bộ cuối 24/06 không có nghĩa đang có 4 bộ thành phẩm trong kho. Dữ kiện nêu rõ còn phải sản xuất 4 bộ.

### 5.2. Các mốc cần chụp

| Mốc chốt | Dòng | Lũy kế đã giao | Còn phải giao | Tồn thành phẩm của dòng | Ghi chú |
|---|---:|---:|---:|---:|---|
| Hết 23/06 | 20 | 0 | 5 | 5 | Hàng đã sẵn sàng, chưa giao |
| Hết 24/06 | 10 | 6 | 4 | 0 | Bốn bộ còn phải sản xuất |
| Hết 24/06 | 20 | 0 | 5 | 5 | Không được dùng để bù dòng 10 |
| Hết 25/06 | 10 | 10 | 0 | 0 | Hoàn tất hai đợt giao |
| Hết 25/06 | 20 | 5 | 0 | 0 | Hoàn tất một đợt giao |

Bảng không tự đặt thêm số lần nhập kho hoặc số chứng từ. Có thể dùng nhiều phiếu nhập để tạo đúng trạng thái, nhưng tổng ròng, tham chiếu và thời điểm phải phù hợp dữ kiện. Đối với linh kiện X, sáu chiếc có sẵn đáp ứng đợt đầu; bốn chiếc đến 25/06 phục vụ phần còn lại, không nhập lùi ngày để làm đẹp kết quả.

Khi kiểm tra yêu cầu giao sớm, tách **ngày khách đề nghị** khỏi **ngày đã xác nhận**. Cam kết giao dòng 10 là 6 bộ ngày 24/06 và 4 bộ ngày 25/06. Không gán toàn bộ 10 bộ cho 24/06 rồi gọi kết quả là giao đúng hạn.

## 6. Đối chiếu chi phí lệnh với giá trị tồn và giá vốn

### 6.1. Không cộng chi phí lệnh vào giá vốn lần thứ hai

Giả sử 100.000 đồng chi phí tạo một bộ đã được phản ánh vào thành phẩm và sau đó chuyển sang giá vốn khi xuất bán. Báo cáo chi phí lệnh vẫn cho biết chi phí nguồn là 100.000, nhưng đó không phải khoản phải cộng thêm vào chi phí của bộ đã bán.

Trong bài, phương trình cuối nhánh là:

```text
Chi phí sản xuất cuối của hai lệnh = 10 × 100.000 + 5 × 80.000
                                 = 1.400.000
Giá trị thành phẩm đã hình thành  = 1.400.000
Giá vốn của toàn bộ hàng đã giao  = 1.400.000
Tồn thành phẩm cuối              = 0
```

Ba số 1.400.000 mô tả ba góc nhìn của cùng dòng giá trị. Không tính `chi phí bán hàng = 1.400.000 + 1.400.000`.

Trong tồn có định giá, goods movement có ảnh hưởng FI và giá trị tồn được cập nhật khi nhập; phương pháp giá phải được kiểm tra trước khi đối chiếu. [SAP Help: Update of Valuated Sales Order Stock](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/0316ba538c95b54ce10000000a174cb4.html).

### 6.2. Bảng kiểm soát cuối 25/06

| Dòng | Chi phí cuối trên lệnh | Giá trị nhập thành phẩm ròng theo mẫu | Giá vốn xuất ròng | Tồn thành phẩm cuối | Chênh lệch giá mẫu |
|---|---:|---:|---:|---:|---:|
| 10 / MO-M10 | 1.000.000 | 1.000.000 | 1.000.000 | 0 | 0 |
| 20 / MO-M20 | 400.000 | 400.000 | 400.000 | 0 | 0 |
| Tổng | 1.400.000 | 1.400.000 | 1.400.000 | 0 | 0 |

Chỉ kết luận bảng này khớp khi chi phí thực tế, sản lượng hoàn tất và chứng từ nhập/xuất đã đủ. Nếu sandbox chưa tập hợp đủ chi phí cuối thì ghi nhận thiếu bằng chứng, không gán bằng tổng tính tay.

Với mẫu đã nhận đủ chi phí và nhập đủ thành phẩm theo các mức định giá trên, tổng nợ chi phí và tổng có do nhập thành phẩm của mỗi lệnh cân bằng; số dư ròng kỳ vọng là 0. Tuy nhiên, số dư bằng 0 tự nó không chứng minh dòng đơn tham chiếu đúng.

### 6.3. Không suy WIP từ lượng chưa giao

Hết 24/06, dòng 10 còn 4 bộ phải sản xuất. Đề không cung cấp mức hoàn thành hoặc chi phí thực tế đã phát sinh cho bốn bộ đó. Vì vậy:

- Không tự ghi WIP bằng `4 × 100.000 = 400.000`.
- Không khẳng định WIP bằng 0 chỉ vì thành phẩm dòng 10 bằng 0.
- Nếu cần chốt WIP trên SAP, lấy dữ liệu chi phí, sản lượng, trạng thái lệnh và phương pháp của đúng cấu hình; giữ kết quả này riêng khỏi bảng giá vốn của sáu bộ đã giao.

400.000 đồng là chi phí cuối dự kiến của phần còn lại theo bộ số liệu, không phải bằng chứng về WIP đã ghi sổ ngày 24/06.

### 6.4. Ghi rõ đích quyết toán, không áp đặt

Trong hồ sơ thực hành, lưu lệnh gửi, quy tắc settlement, đích nhận, kỳ và chứng từ nếu có phát sinh. Tài liệu kế toán sản xuất của SAP mô tả các trường tham chiếu đơn/dòng trong MTO và cách trình bày chênh lệch theo mô hình đó; các trường thông tin không có nghĩa mọi giá trị đều được quyết toán thêm vào SO. [SAP Help: Settlement in Make-to-Order](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/5a41d7cb410b474bb631977a4c5496d3.html).

Bộ số liệu không có chênh lệch giá nên không cần bịa một khoản settlement 100.000 đồng để giải thích linh kiện X. Chi phí tăng do X đã nằm trong 100.000 đồng/bộ. Nếu hệ thống sinh chênh lệch khác 0, phải chỉ ra nguyên nhân cấu hình hoặc giao dịch khác mẫu trước khi chấp nhận kết quả.

## 7. Tách PGI, billing và ghi sổ FI

### 7.1. Sơ đồ giá trị, không phải danh mục tài khoản triển khai

Trong mô hình bài, có thể đọc các bước theo sơ đồ sau:

| Sự kiện | Tác động giá trị minh họa | Bằng chứng phải xem |
|---|---|---|
| Phát sinh vật tư/công trên lệnh | Tập hợp chi phí sản xuất | Dòng chi phí và đối tượng lệnh đúng |
| Nhập thành phẩm | Tăng tồn thành phẩm có định giá; ghi có lệnh theo cơ chế áp dụng | Phiếu nhập và dòng giá trị liên quan |
| Xuất giao khách đã ghi sổ (PGI) | Giảm tồn, ghi nhận giá vốn trong mô hình mẫu | Chứng từ xuất và chứng từ kế toán |
| Billing đã chuyển FI | Ghi nhận phải thu và doanh thu theo giả định bài | Billing/item và chứng từ kế toán đi kèm |
| Khách thanh toán | Giảm phải thu theo chứng từ thu tiền thực tế | Ngoài dữ kiện của bài, không tự đánh dấu đã thu |

SAP phân biệt bước goods issue với bước billing chuyển sang kế toán. Bài dùng logic đọc chuỗi chứng từ đó, không áp nguyên cấu hình Sell from Stock sang MTO. Mốc ghi nhận doanh thu của bài đã được giả định rõ; không suy ra chính sách doanh thu phổ quát từ ngày xuất kho. [SAP Learning: Processing Delivery, Goods Issue, and Billing](https://learning.sap.com/courses/applying-business-processes-in-sap-s-4hana-sales-execution-and-order-management/processing-delivery-goods-issue-and-billing-in-sell-from-stock_1f5c7b3d-8a2e-4c9f-9b4d-3e6a1f8c2d0b).

Không nhập các tài khoản hoặc số chứng từ minh họa vào hệ thống thật. Cấu hình tài khoản và chiều phân tích phụ thuộc hệ thống thử, công ty, ledger và thiết kế CO.

### 7.2. Đối chiếu ba đợt giao/billing

| Ngày | Dòng | Số bộ giao trong ngày | Giá vốn trong ngày | Doanh thu trong ngày | Lãi gộp trong ngày |
|---|---:|---:|---:|---:|---:|
| 24/06 | 10 | 6 | 600.000 | 900.000 | 300.000 |
| 25/06 | 10 | 4 | 400.000 | 600.000 | 200.000 |
| 25/06 | 20 | 5 | 400.000 | 700.000 | 300.000 |
| Tổng | | 15 | 1.400.000 | 2.200.000 | 800.000 |

Doanh thu phải truy tới billing đã chuyển FI của đúng đợt. Ví dụ, nếu ngày 25/06 có billing dòng 10 nhưng chưa chuyển FI, bảng theo SD có thể hiện thêm 600.000 trong khi sổ FI chưa ghi. Trạng thái này là chênh lệch cần xử lý, không phải lý do để tự cộng 600.000 vào sổ đối chiếu FI.

Cùng lúc, việc đã ghi giá vốn không chứng minh đã ghi doanh thu. Báo cáo chốt ngày phải phản ánh hai trạng thái riêng, kể cả khi giả định mong muốn là hoàn tất cả hai trong ngày.

## 8. Đối chiếu thay đổi linh kiện và lãi gộp

### 8.1. Cầu nối từ dự toán đến kết quả cuối

| Chỉ tiêu | Dòng 10 ban đầu | Dòng 10 sau bổ sung X | Mức thay đổi |
|---|---:|---:|---:|
| Doanh thu đủ 10 bộ | 1.500.000 | 1.500.000 | 0 |
| Tổng chi phí | 900.000 | 1.000.000 | +100.000 |
| Lãi gộp | 600.000 | 500.000 | −100.000 |

Phần tăng 100.000 bằng `10 X × 10.000`. Dòng 20 không có thay đổi: doanh thu 700.000, chi phí 400.000, lãi gộp 300.000. Toàn đơn có lãi gộp ban đầu 900.000, cuối nhánh còn 800.000.

Đối với đợt sáu bộ ngày 24/06, chi phí tăng tương ứng là 60.000 so với mức ban đầu; lãi gộp đợt này từ 360.000 xuống 300.000. Phần bốn bộ ngày 25/06 chịu 40.000 còn lại. Đây là phân tích ảnh hưởng theo số bộ đã giao, không phải một bút toán bổ sung ngoài giá vốn đã tính.

### 8.2. Hai phép tính sai cần nhận ra

**Sai thứ nhất: giữ giá vốn cũ rồi quên X.** Nếu vẫn dùng 90.000/bộ cho dòng 10, giá vốn bị thiếu 100.000 và lãi gộp bị nâng từ 500.000 lên 600.000.

**Sai thứ hai: dùng giá cuối rồi cộng X lần nữa.** Nếu giá vốn đã là 1.000.000 mà cộng thêm 100.000 chi phí X, lãi gộp bị hạ sai xuống 400.000. Bằng chứng đúng là truy chi phí X vào lệnh và giá thành cuối, không tạo thêm một lớp chi phí.

Muốn kết luận giảm lãi do thay đổi đã duyệt, cần cả phê duyệt bổ sung X, nguồn chi phí tăng trên MO-M10 và bằng chứng giá bán không đổi. Chỉ nhìn chênh lệch báo cáo cuối kỳ không đủ để quy trách nhiệm cho thay đổi này.

## 9. Kiểm tra việc lấy nhầm tồn dòng 20

### 9.1. Mục đích phép thử

Cuối 24/06, dòng 10 thiếu bốn bộ để giao đủ, trong khi dòng 20 có năm bộ sẵn sàng. Tổng vật lý tại nhà máy không cho phép bỏ qua quyền sử dụng tồn của từng dòng.

Chỉ thực hiện thử âm trên bản sao hoặc sandbox có quyền phù hợp. Thử chọn phần tồn mang khóa SO-M6/20 cho nhu cầu SO-M6/10 mà không có nghiệp vụ chuyển/đổi được phê duyệt. Kết quả mong đợi của bài là từ chối việc cấp hàng sai dòng, lưu thông báo hoặc bằng chứng kiểm soát tương đương.

Không coi nội dung thông báo SAP là chuỗi cố định trên mọi phiên bản. Điều kiện đánh giá là không có xuất kho thực thành công và không có giảm tồn dòng 20 để giao dòng 10.

### 9.2. Bằng chứng trước và sau

| Nội dung | Trước thử | Sau thử bị từ chối |
|---|---|---|
| Dòng 10 đã giao lũy kế | 6 bộ | 6 bộ |
| Dòng 10 còn phải sản xuất/giao | 4 bộ | 4 bộ |
| Tồn dòng 20 | 5 bộ, 400.000 đồng | 5 bộ, 400.000 đồng |
| Xuất kho/billing phát sinh từ lần thử | Chưa có | Không có |
| Hồ sơ phép thử | Người thử, giờ thử, khóa tồn nguồn/đích | Thông báo và ảnh/trích xuất chứng minh không ghi sổ |

Nếu hệ thống cho phép xuất thành công, bài thử **không đạt**. Giữ bằng chứng và chuyển người phụ trách xác định nguyên nhân thiết kế hoặc cấu hình. Không đổi tham chiếu chứng từ, chuyển hàng ngầm hoặc hợp thức hóa báo cáo bằng cách đổi tên dòng sau khi xuất.

## 10. Quy trình thực hành có kiểm soát

### Bước 1: Chốt phạm vi và ảnh chụp ban đầu

Xác nhận dữ liệu dùng cho NM01, KH-M và SO-M6; giữ múi giờ Việt Nam. Chọn cùng công ty, ledger, tiền tệ VND và ngày chốt cho mọi bảng. Trong trích xuất thực tế cần phân biệt ngày nghiệp vụ, ngày chứng từ, ngày hạch toán và thời điểm chạy báo cáo.

Lưu mô hình tồn và giá, nguồn dự toán ban đầu, quyết định bổ sung X và lịch giao đã được hai bên chấp thuận. Nếu thiếu một trong các dữ kiện làm thay đổi giá trị, tạm đánh dấu chưa đủ cơ sở thay vì tự điền.

### Bước 2: Xác minh cấu trúc từng dòng

Mở dòng 10 và 20, truy lệnh sản xuất tương ứng và phần tồn theo đơn. Kiểm tra khóa trước khi so số tiền. Một báo cáo gộp đủ 1.400.000 vẫn chưa đạt nếu MO-M10 mang tham chiếu dòng 20.

### Bước 3: Đối chiếu mốc 24/06

Xác nhận dòng 10 giao và billing sáu bộ; kiểm tra giá vốn 600.000, doanh thu 900.000 trong sổ theo giả định. Xác nhận dòng 20 còn đủ năm bộ trị giá 400.000; không ghi nhận doanh thu của dòng 20 tại mốc này.

Giữ bốn bộ còn phải sản xuất của dòng 10 trong danh sách cần hoàn tất. Không đưa bốn bộ vào tồn thành phẩm, không tự tính WIP và không tạo giao hàng giả để khớp hạn đề nghị ban đầu.

### Bước 4: Thử kiểm soát sai dòng

Thực hiện phép thử tại mục 9 trên bản sao. Sau thử, đọc lại tồn và danh sách chứng từ; ảnh thông báo lỗi mà không kiểm tra hậu trạng thái chưa đủ để xác nhận không có tác động.

### Bước 5: Đối chiếu mốc 25/06

Kiểm tra bốn X còn lại đến đúng ngày, phần sản xuất bổ sung của dòng 10 và giao bốn bộ còn lại. Đối chiếu riêng đợt giao năm bộ dòng 20. Theo dõi từng billing tới FI; không chỉ đánh dấu trạng thái hoàn tất chung của đơn.

### Bước 6: Chốt chi phí và chênh lệch

Đối chiếu chi phí cuối 1.000.000 trên MO-M10 và 400.000 trên MO-M20 với nhập, xuất và số dư. Lưu quy tắc/đích settlement của hệ thống thử, kể cả khi số tiền chênh lệch bằng 0. Không tạo settlement bổ sung cho 100.000 chi phí X đã bao gồm.

### Bước 7: Ký nhận bộ bằng chứng

Mỗi người phụ trách xác nhận phần mình: PP/CO về chi phí lệnh, MM/kho về tồn và xuất, SD về dòng giao/billing, FI về chứng từ ghi sổ. Kết luận chỉ nêu điều đã có bằng chứng. Chưa có dữ liệu thanh toán thì ghi 'chưa kiểm tra thu tiền', không ghi 'đã thanh toán'.

## 11. Những chênh lệch thường gặp và hướng khoanh vùng

| Hiện tượng | Kiểm tra trước | Hướng xử lý trong phạm vi đối chiếu |
|---|---|---|
| Tổng đơn khớp, lợi nhuận từng dòng sai | SO/item trên lệnh, nhập, xuất và billing | Mở chuỗi nguồn, tìm điểm chuyển sai khóa; không bù chéo |
| Doanh thu bị nhân đôi | Số dòng sau khi ghép nhiều xuất với nhiều billing | Tổng hợp riêng từng nguồn, sửa quan hệ ghép; giữ chứng từ gốc |
| Có billing, FI thiếu doanh thu | Trạng thái chuyển kế toán và chứng từ FI | Ghi nhận lỗi chuyển FI; xử lý theo quyền nghiệp vụ, không thêm dòng tính tay giả |
| Giá vốn dòng 10 thiếu 100.000 | Giá định giá, chi phí X, mức 90.000 hay 100.000 | Tách dự toán cũ khỏi giá cuối; xác định chênh lệch cấu hình nếu có |
| Giá vốn dòng 10 thừa 100.000 | Chi phí X đã nằm trong 1.000.000 chưa | Loại cộng trùng trong bảng phân tích; không tự xóa bút toán nguồn |
| Cuối 24/06 dòng 20 thiếu bốn bộ | Xuất/chuyển tồn theo SO/item | Lần thử sai dòng đã tạo tác động hoặc có giao dịch ngoài mẫu; giữ bằng chứng |
| Lệnh có số dư sau khi giao đủ | Chi phí ghi muộn, thiếu nhập, hủy/đảo hoặc định giá khác mẫu | Đối chiếu theo lệnh và kỳ trước khi quyết toán |
| Báo cáo khác nhau giữa hai lần chạy | Ngày hạch toán và giao dịch phát sinh sau lần chụp trước | Đánh dấu phiên bản trích xuất, chạy lại cùng mốc và phạm vi |

Không dùng bút toán thủ công chỉ để làm số báo cáo bằng nhau. Mục tiêu là xác định giao dịch hoặc cấu hình gây chênh lệch, rồi áp dụng quy trình sửa sai đã được phân quyền và phê duyệt trong môi trường thử.

## 12. Bài thực hành độc lập

### Đề bài

Dùng dữ kiện ở mục 3 và chưa xem phần tự đối chiếu. Lập hồ sơ gồm các phần sau:

1. Một trang ghi mô hình MTO, cách định giá tồn, khóa SO/item và quy tắc/đích nhận chi phí áp dụng trong sandbox.
2. Bảng ánh xạ hai dòng đơn tới lệnh sản xuất và toàn bộ chứng từ nhập, xuất, billing, FI liên quan. Nếu chưa có hệ thống, chỉ lập mẫu cột, không bịa số chứng từ.
3. Bảng chốt hết 24/06 về đã giao, còn phải sản xuất/giao, tồn thành phẩm, doanh thu và giá vốn của từng dòng.
4. Bảng giao/billing trong ngày 25/06, tách riêng bốn bộ dòng 10 và năm bộ dòng 20.
5. Bảng cuối nhánh về chi phí lệnh, giá vốn, doanh thu, lãi gộp, tồn và phần còn phải giao.
6. Cầu nối giải thích ảnh hưởng của X so với dự toán ban đầu.
7. Hồ sơ phép thử lấy nhầm bốn bộ của dòng 20, gồm trước thử, kết quả từ chối và hậu trạng thái.

Viết rõ một điều chưa thể kết luận tại mốc 24/06 và dữ liệu còn thiếu để kết luận điều đó. Giải thích vì sao không được cộng cả chi phí lệnh lẫn giá vốn vào chi phí hàng bán của toàn đơn.

---

### Tự đối chiếu sau khi hoàn thành

**Mốc hết 24/06:** dòng 10 đã giao 6, còn phải sản xuất/giao 4; doanh thu 900.000, giá vốn 600.000, lãi gộp 300.000. Dòng 20 chưa giao, còn đủ 5 bộ trị giá 400.000; chưa có doanh thu hoặc giá vốn xuất bán của dòng 20 trong nhánh.

**Riêng ngày 25/06:** dòng 10 giao thêm 4, doanh thu thêm 600.000, giá vốn thêm 400.000, lãi gộp thêm 200.000. Dòng 20 giao 5, doanh thu 700.000, giá vốn 400.000, lãi gộp 300.000.

**Lũy kế hết 25/06:**

| Chỉ tiêu | Dòng 10 | Dòng 20 | Toàn SO-M6 |
|---|---:|---:|---:|
| Đã giao | 10 bộ | 5 bộ | 15 bộ |
| Còn phải giao | 0 | 0 | 0 |
| Tồn thành phẩm riêng | 0 | 0 | 0 |
| Doanh thu | 1.500.000 | 700.000 | 2.200.000 |
| Giá vốn | 1.000.000 | 400.000 | 1.400.000 |
| Lãi gộp | 500.000 | 300.000 | 800.000 |

Lãi gộp dòng 10 giảm 100.000 so với dự toán do 10 X bổ sung mà giá bán giữ nguyên. Không phải giảm 200.000: chi phí X đã nằm trong mức cuối 100.000/bộ.

WIP của bốn bộ chưa hoàn tất tại 24/06 chưa thể kết luận từ đề; cần số phát sinh thực tế và cách xử lý WIP của lệnh. Số lượng chưa giao không thay thế dữ liệu đó.

Phép thử sai dòng đạt khi không xuất thành công, không sinh billing/FI mới và tồn dòng 20 vẫn là năm bộ, 400.000. Nếu chỉ có ảnh thông báo mà thiếu đọc lại tồn/chứng từ, hồ sơ chưa đủ.

## 13. Tiêu chí hoàn tất hồ sơ đối chiếu

- [ ] Mỗi dòng đơn giữ được khóa xuyên suốt lệnh, tồn, nhập/xuất, billing và FI.
- [ ] Số liệu 24/06 và 25/06 được tách, không dùng tổng cuối để thay trạng thái giữa kỳ.
- [ ] Từng dòng và toàn đơn đều cân bằng số lượng, giá trị theo mô hình mẫu.
- [ ] Chi phí cuối dòng 10 đã bao gồm X, không cộng X hoặc chi phí lệnh vào giá vốn lần nữa.
- [ ] Billing có bằng chứng chuyển FI; trạng thái thanh toán không bị suy diễn.
- [ ] Tồn dòng 20 không bị dùng bù dòng 10; phép thử sai dòng có hậu kiểm.
- [ ] Đích settlement được ghi theo cấu hình thật, không mặc định mọi MTO đều quyết toán vào SO.
- [ ] WIP và mọi khác biệt với giả định mẫu được nêu là chưa xác định hoặc có hồ sơ riêng.

Thông điệp chính: **đối chiếu theo dòng đơn là theo dõi cùng một lượng và cùng một dòng giá trị qua nhiều phân hệ**, không phải cộng tất cả con số chi phí nhìn thấy. Chỉ khi tham chiếu đúng, thời điểm đúng và trạng thái ghi sổ rõ ràng, lãi gộp 800.000 đồng của SO-M6 mới là kết quả có thể giải thích và kiểm chứng.
