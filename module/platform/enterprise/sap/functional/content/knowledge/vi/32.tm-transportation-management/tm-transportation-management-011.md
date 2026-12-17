# Thực hành truy delivery qua EWM, lệnh vận tải và freight settlement đến hóa đơn nhà vận tải cùng chi phí FI hoặc CO

Một delivery đã xuất kho, một freight order đã hoàn thành và một hóa đơn đã ghi sổ không phải ba lần phát sinh cùng một chi phí. Đây là các lớp bằng chứng khác nhau của cùng một dịch vụ. Bài thực hành này nối chúng thành đường truy vết hai chiều: từ hàng đã giao đến khoản phải trả nhà vận tải, rồi quay lại từ dòng chi phí để xác nhận dịch vụ thực sự thuộc chuyến nào.

Phạm vi là SAP Functional, kết hợp SD/Logistics Execution, EWM, TM, MM và FI/CO. Mục tiêu không phải thuộc một chuỗi số chứng từ mẫu, mà là phát hiện một liên kết thiếu, một phụ phí lặp hoặc một khoản chi phí bị ghi hai lần.

## 1. Kết quả cần đạt và giới hạn thực hành

Sau bài học, người học có thể:

- Lần từ delivery ERP sang chứng từ xuất kho EWM, tác vụ kho và dữ liệu hàng thực xuất.
- Xác định freight order nào nhận lượng hàng đó, không nhầm freight unit với tác vụ lấy hàng.
- Truy giá trị được chấp nhận qua freight settlement đến chứng từ mua dịch vụ, nghiệm thu và hóa đơn nếu mô hình tích hợp đang dùng hỗ trợ.
- Đọc dòng hạch toán và đối tượng nhận chi phí để phân biệt chi phí bán hàng với giá vốn hoặc giá trị tồn kho.
- Giải thích tại sao hóa đơn khớp khoản đã trích trước không làm chi phí tăng thêm lần thứ hai.
- Chứng minh một thông điệp gửi lại hoặc một bản sao hóa đơn không tạo thêm xuất kho, chuyến hoặc công nợ.

**Đây là bài tập trên dữ liệu giả lập.** Các mã TM-08, FO-81, FO-82 và VC-02 là khóa nghiệp vụ của đề. Không dùng tài khoản ngân hàng thật, không truyền lệnh thanh toán và không thao tác hệ thống sản xuất. Nội dung mô tả cách kiểm tra; không khẳng định đã chạy một hệ thống SAP.

Trước khi làm trên sandbox, ghi rõ phiên bản SAP, TM embedded hay side-by-side, EWM embedded hay decentralized, cơ chế tích hợp và quy trình quyết toán được bật. Mô hình tham chiếu trong bài là quyết toán cước giao hàng với nhà vận tải qua tích hợp TM–MM và đối chiếu hóa đơn nhà cung cấp.

Không mặc định mọi hệ thống có cùng app, giao dịch, trạng thái, loại chứng từ hoặc cách tạo dịch vụ. Nếu sandbox dùng lean service, quy trình Public Edition hay mô hình khác, lập bảng tương đương theo tài liệu đúng release. Không ép dữ liệu theo giao diện của một phiên bản khác.

## 2. Ca TM-08: hàng đã đi đâu, tiền thuộc chuyến nào?

Công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam. Ca chính dùng VND, thuế, chiết khấu và chênh lệch tỷ giá bằng 0. Hàng HH-08 tính theo chiếc; mỗi chiếc nặng 1 kg. Xe chở tối đa 50 kg.

Kho đã nhận đủ 100 chiếc, gồm 60 tại A01 trong HU-81 và 40 tại A02 trong HU-82. Đơn SO-08 bán 75 chiếc cho KH-08. Hai lượt giao được tách như sau:

| Khóa nghiệp vụ | Ngày xuất thực | Delivery | Nguồn lấy trong đề | Lượng và tải | Nhà vận tải |
|---|---|---|---|---:|---|
| FO-81 | 10/06 | DL-81 | A01, HU-81 | 50 chiếc, 50 kg | VC-02 |
| FO-82 | 11/06 | DL-82 | A02, HU-82 | 25 chiếc, 25 kg | VC-02 |

Khi xác nhận lấy 25 chiếc cho DL-82, máy quét gửi lại cùng tác vụ. Đây không phải yêu cầu xuất thêm 25 chiếc. Phiếu DL-82 của kho thuê ngoài đến ERP lúc 07:30 ngày 12/06, trong khi giờ xuất thực là 08:30 ngày 11/06. Phải giữ đúng liên kết với FO-82 và ngày nghiệp vụ gốc.

Biểu cước giả lập cho **mỗi chuyến**:

- Phí cố định: 200.000 đồng.
- Phí theo tải thực giao: 8.000 đồng/kg.
- Phụ phí: 50.000 đồng, đúng một lần mỗi chuyến.

VC-02 đề nghị 1.150.000 đồng vì tính lặp một phụ phí. Doanh nghiệp chỉ chấp nhận 1.100.000 đồng sau điều chỉnh. Khoản này là chi phí bán hàng, chưa thanh toán. Không cộng nó vào giá nhập HH-08.

Ngày 12/06, KH-08 trả 5 chiếc từ DL-82 theo RT-08, vào HU-RT08 tại A02. Việc trả hàng không tự chứng minh có thêm dịch vụ vận tải tính phí. Đề không cung cấp hợp đồng cước thu hồi; không tạo thêm chuyến hoặc tự trừ cước giao ban đầu.

## 3. Tách đường hàng, đường dịch vụ và đường tiền

### 3.1. Đường hàng

```text
SO-08
  ├─ DL-81 ─ chứng từ EWM liên quan ─ tác vụ lấy/xuất 50 chiếc ─ FO-81
  └─ DL-82 ─ chứng từ EWM liên quan ─ tác vụ lấy/xuất 25 chiếc ─ FO-82
                    └─ RT-08: nhánh trả lại 5 chiếc, không xuất lần hai
```

Delivery ERP là điểm nối nghiệp vụ, không nhất thiết mang cùng số với outbound delivery order trong EWM. HU mô tả kiện và lượng; warehouse task mô tả việc kho; freight unit là đối tượng nhu cầu để TM lập kế hoạch; freight order tổ chức dịch vụ vận tải. Không thay thế các khóa này cho nhau chỉ vì chúng cùng liên quan DL-82.

Trong mô hình delivery-based thích hợp, delivery liên kết nhu cầu TM và outbound delivery order EWM. Cách ánh xạ cụ thể phải được kiểm tra trong document flow hoặc reference của release đang dùng. SAP trình bày mô hình tham chiếu trong [Example Process: Delivery- and Order-Based Planning (Outbound)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/9e4c7843349e4fec94eace1636f70f10.html).

### 3.2. Đường dịch vụ và công nợ

```text
FO-81 / FO-82
  → các dòng cước được duyệt
  → freight settlement document (FSD)
  → tham chiếu mua dịch vụ / service entry sheet trong MM, khi áp dụng
  → hóa đơn nhà vận tải sau kiểm tra
  → chứng từ FI và khoản phải trả VC-02
```

Theo mô hình TM–MM được SAP mô tả, FSD chuyển cơ sở quyết toán sang MM, nơi có các chứng từ hỗ trợ nghiệm thu và kiểm tra hóa đơn. FSD có thể bao gồm một hoặc nhiều freight order; không được suy số FSD hay số PO chỉ từ việc đề có hai chuyến. Xem [Creating Freight Settlement Documents](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/creating-freight-settlement-documents).

### 3.3. Đường chi phí

```text
Dòng chi phí được ghi nhận
  ← chứng từ kế toán và tham chiếu nguồn
  ← nghiệp vụ nghiệm thu / quyết toán / kiểm tra hóa đơn tương ứng
  ← FSD và các dòng cước
  ← FO và delivery thực sự đã phục vụ
```

FI trả lời khoản chi phí và công nợ được ghi vào tài khoản nào. CO hoặc thông tin account assignment trả lời đối tượng nào chịu chi phí nếu cấu hình có yêu cầu. Hai góc nhìn không có nghĩa phải cộng hai con số bằng nhau thành chi phí gấp đôi.

Không tự đặt mã tài khoản, cost center hoặc profitability segment cho TM01. Người học phải ghi giá trị thực tế từ sandbox và căn cứ cấu hình đã duyệt; nếu chưa có, đánh dấu thiếu bằng chứng, không lấy một mã từ ca khác để điền.

## 4. Chuẩn bị sổ truy vết trước khi mở chứng từ

Tạo một bảng làm việc trên giấy hoặc công cụ thử đã được cho phép. Bảng không cần lưu trong hệ thống sản xuất. Một dòng bảng nên đại diện cho một quan hệ có thể kiểm chứng, không phải một suy đoán.

| Lớp | Dữ liệu phải thu | Câu hỏi cần trả lời |
|---|---|---|
| Delivery ERP | Số, item, hàng, lượng, ngày xuất, trạng thái | DL-81 và DL-82 có đúng 50 và 25 chiếc không? |
| EWM | Số chứng từ, reference ERP, item, warehouse task, HU, lượng xác nhận | Việc lấy và xuất có liên kết đúng delivery không? |
| TM | FO, reference delivery/item, carrier, tải, mốc thực hiện | Có đúng hai chuyến và VC-02 không? |
| Cước | Charge type, cơ sở tính, đơn vị, giá, phụ phí, phiên bản tính | Dùng tải thực giao hay tải kế hoạch? Phụ phí lặp ở đâu? |
| FSD | Số, item, FO nguồn, giá trị, trạng thái chuyển | Phạm vi quyết toán có chồng với một FSD khác không? |
| MM | PO/item, SES hoặc đối tượng tương đương, lịch sử nhận dịch vụ | Nghiệm thu đúng khoản cước nào, giá trị nào? |
| Invoice | Nhà cung cấp, số hóa đơn ngoài, tham chiếu PO/FSD, số tiền | Đây là bản đúng hay bản trùng/sai đang giữ? |
| FI/CO | Company code, năm tài chính, số chứng từ, dòng, tài khoản, đối tượng | Chi phí ròng và công nợ đang nằm ở đâu? |

Dùng khóa đầy đủ. Một số chứng từ kế toán có thể xuất hiện lại ở năm khác hoặc công ty khác; số đơn lẻ không đủ định danh. Với reference ngoài, giữ cả source system khi có nhiều hệ thống.

Đừng coi một ảnh màn hình hiện tổng 1.100.000 là bằng chứng đủ. Nó chưa cho biết tổng có bao gồm nhầm chuyến, bỏ sót dòng hoặc trộn tiền tệ hay không. Phải nối tổng với các item nguồn.

### Bốn thông tin môi trường không được bỏ trống

1. Release và mô hình tích hợp đã chọn.
2. Cách tìm document flow/reference từ delivery đến TM/EWM.
3. Điều kiện tạo hoặc chuyển FSD và cách xem lỗi chuyển.
4. Quy trình mua dịch vụ, nghiệm thu và invoice verification đang được cấu hình.

Nếu thiếu một thông tin, tiếp tục phần tính và lập bảng dự kiến, nhưng không giả nhận một số chứng từ hoặc trạng thái SAP đã tồn tại. Tách rõ “kết quả tính theo đề” và “bằng chứng đã quan sát trên sandbox”.

## 5. Thao tác truy vết theo tám điểm dừng

### Điểm dừng 1 — Chốt hai delivery và lượng xuất

Mở hoặc mô phỏng hồ sơ DL-81 và DL-82. Thu thập dòng HH-08, lượng thực xuất, đơn vị và liên kết SO-08. Không dùng lượng trên đơn bán thay cho lượng thực xuất.

- DL-81 phải giải thích được 50 chiếc.
- DL-82 phải giải thích được 25 chiếc.
- Tổng xuất ban đầu: 75 chiếc.
- RT-08 là nhánh nhập trả 5 chiếc, không làm tổng dịch vụ vận tải tự đổi thành một delivery 70 chiếc.

Nếu thấy tổng 100 chiếc được “xuất” vì quét lặp DL-82, dừng kiểm tra cước. Nền lượng đang sai nên phép tính vận tải phía sau không đáng tin. Lần theo mã tác vụ và chứng từ phát sinh thực sự; không sửa một dòng tổng để che giao dịch lặp.

### Điểm dừng 2 — Đối chiếu EWM và HU

Từ reference delivery, tìm chứng từ EWM liên quan. Ghi item, warehouse task và lượng đã xác nhận theo từng HU. Kiểm tra số bản ghi phát sinh thực, không chỉ trạng thái thông điệp “đã nhận”.

Sau hai lần giao và RT-08, dấu kiểm soát tồn của đề là:

| Vị trí | HU | Lượng cuối |
|---|---|---:|
| A01 | HU-81 | 10 chiếc |
| A02 | HU-82 | 15 chiếc |
| A02 | HU-RT08 | 5 chiếc |
| **Tổng** | Ba HU riêng | **30 chiếc** |

Tổng này là bằng chứng hỗ trợ về lượng hàng, không phải căn cứ tự phân bổ cước bán vào tồn kho.

Với DL-82, giữ ba mốc khác nhau: xuất thực 11/06 08:30, ERP nhận phiếu 12/06 07:30 và mốc kiểm tra hiện tại. Độ trễ ghi nhận là 23 giờ. Nhận phiếu muộn không tạo một chuyến mới ngày 12/06.

### Điểm dừng 3 — Nối đúng freight order

Trong hồ sơ vận tải, tìm reference tới từng delivery và item. Ghi FO, carrier, khối lượng và các mốc thực hiện. Nếu một delivery được chia nhiều item hoặc một nhu cầu có nhiều freight unit, lập chi tiết rồi cộng một lần theo dịch vụ thực tế.

Đối với đề này, bảng nối phải thể hiện DL-81 → FO-81 và DL-82 → FO-82. Không gán RT-08 vào FO-82 như một lượng giao mới.

Một FO có trạng thái hoàn thành không tự chứng minh MM đã nhận FSD. Một FSD đã tạo không tự chứng minh hóa đơn đã ghi sổ. Giữ riêng trạng thái thực hiện, tính cước, quyết toán và công nợ trong bảng.

### Điểm dừng 4 — Khóa cơ sở tính và xử lý sai 50.000 đồng

Kiểm tra cước theo tải thực giao, đơn vị kg và quy tắc phụ phí một lần mỗi chuyến. Ghi bảng dự kiến trước khi so với hóa đơn.

| Thành phần | FO-81, 50 kg | FO-82, 25 kg |
|---|---:|---:|
| Phí cố định | 200.000 | 200.000 |
| Phí theo tải | 400.000 | 200.000 |
| Phụ phí hợp lệ | 50.000 | 50.000 |
| **Tổng dự kiến** | **650.000** | **450.000** |

Phân biệt ba giá trị: nhà vận tải đề nghị 1.150.000; được chấp nhận sau điều chỉnh 1.100.000; phần bị loại 50.000. Không giảm tùy ý dòng giá để tổng cuối trông đúng. Bằng chứng phải chỉ ra phụ phí nào trùng, ai duyệt và bản tính nào được dùng cho quyết toán.

Nếu sandbox đã có hóa đơn sai được ghi sổ, đó là nhánh sửa sai riêng cần quy trình đảo/điều chỉnh được duyệt. Không giả vờ hóa đơn chưa tồn tại, cũng không tạo thêm bản “đúng” làm tăng công nợ.

### Điểm dừng 5 — Từ FO đến FSD

Tìm các item FSD tham chiếu FO-81 và FO-82. Ghi giá trị từng phần, số lần quyết toán, trạng thái chuyển và thông báo lỗi nếu có.

FSD riêng cho từng FO và FSD gộp hai FO có thể cùng đáp ứng đề nếu cấu hình và điều kiện gom cho phép. Điều cần chứng minh là:

- Mọi dòng cước hợp lệ được bao phủ.
- Không dòng nào được quyết toán hai lần.
- Tổng phạm vi đã chấp nhận là 1.100.000.
- Các phiên bản hủy, điều chỉnh hoặc quyết toán một phần được nhận diện và đối chiếu ròng.

Không tự đặt FSD-81 hay FSD-82 như số do hệ thống sinh. Nếu cần nhãn trên giấy, ghi rõ “nhãn bảng làm việc, không phải SAP document ID”.

### Điểm dừng 6 — Từ FSD đến mua và nghiệm thu dịch vụ

Dùng reference được hệ thống cung cấp để tới PO dịch vụ và SES hoặc chứng từ tương đương của mô hình đã chọn. Không lập tay một PO khác chỉ vì chưa thấy dữ liệu ngay sau khi gửi FSD.

Đối chiếu:

- Nhà cung cấp dịch vụ và invoicing party phù hợp hồ sơ VC-02.
- Công ty, tổ chức mua, tiền tệ và điều kiện xử lý đúng phạm vi.
- Item hoặc phần giá trị nhận dịch vụ được nối về FO/FSD.
- Giá trị nghiệm thu hợp lệ khớp dịch vụ thực hiện, không bao gồm phụ phí bị loại.
- Account assignment giải thích được đường ghi chi phí bán hàng.

Nếu TM báo đã gửi nhưng chưa có tham chiếu MM, xem trạng thái nhận và lỗi tích hợp trước. Một lần gửi lại cần dùng đúng cơ chế khôi phục và khóa tương quan của hệ thống; không tạo FSD mới để “thử cho đến khi thấy PO”.

### Điểm dừng 7 — Từ chứng từ dịch vụ đến hóa đơn VC-02

Chọn quy trình carrier invoice verification của môi trường thử. Đề không chọn self-billing/ERS nên không đồng thời tạo một hóa đơn thủ công và một bản tự quyết toán cho cùng dịch vụ.

SAP mô tả việc sử dụng dữ liệu TM trong quá trình kiểm tra hóa đơn MM; các reference như PO giúp định vị đúng phạm vi khi có nhiều chứng từ quyết toán. Người học cần kiểm tra dữ liệu tham chiếu thực tế, không chỉ tìm theo tên nhà vận tải. Xem [Integration: Invoice Processing (MM-IV/SD-BIL) with TM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/8a0c5d09a7794ae6938f9c8184f4251f.html).

Giữ số hóa đơn ngoài thực tế, ngày, tổng tiền và reference trong hồ sơ. Đề chỉ đặt tên nghiệp vụ cho hóa đơn VC-02, không cung cấp số invoice thật do SAP cấp.

Không chọn hóa đơn AR-08 của khách làm hóa đơn nhà vận tải. AR-08 liên quan bán 75 chiếc, tổng tiền hàng 12.000.000; còn hóa đơn VC-02 liên quan mua dịch vụ chở hàng. Cùng một delivery không làm chúng thành một khoản phải thu/phải trả.

### Điểm dừng 8 — Từ hóa đơn về FI/CO và quay ngược

Mở chứng từ kế toán gắn với nghiệp vụ dịch vụ/hóa đơn. Xem dòng chi phí, tài khoản trung gian nếu có và phải trả VC-02. Thu thập account assignment có hiệu lực; nếu có báo cáo CO, đối chiếu cùng phạm vi và cùng tiền tệ.

Truy ngược ít nhất một dòng 450.000 đồng về FO-82, rồi về DL-82 và 25 kg thực giao. Nếu khoản chi phí đã gộp, dùng chi tiết phân bổ và nguồn trước khi gộp để chứng minh phần đóng góp; không yêu cầu sổ cái nhất thiết có riêng một dòng 450.000.

Trong mô hình có phân bổ cước, SAP phân biệt luồng ghi vào định giá vật tư và luồng chi phí theo bản chất nghiệp vụ. Bài này quy định cước giao khách là chi phí bán hàng; cần kiểm tra kết quả phù hợp, không mặc định cứ có HH-08 trong reference là tăng giá tồn. Tham khảo [Posting of Allocated Freight Costs](https://help.sap.com/docs/SAP_S4HANA_CLOUD/61e246f4b34c4e1790d8b7651c0b40a8/9265b145e72b4a3caddc5419756e75d0.html) cho mô hình Public Edition tương ứng, không áp nguyên giao diện đó cho mọi release.

## 6. Kiểm soát kế toán: một dịch vụ chỉ tạo một chi phí ròng

### 6.1. Sổ minh họa hai giai đoạn

Giả sử sandbox đang dùng mô hình ghi nhận chi phí khi nghiệm thu/trích trước và hóa đơn sau đó khớp hoàn toàn. Bảng sau chỉ minh họa bản chất, không quy định tài khoản SAP hay journal template.

| Giai đoạn | Nợ minh họa | Có minh họa | Giá trị |
|---|---|---|---:|
| Ghi nhận dịch vụ hợp lệ | Chi phí bán hàng | Khoản trung gian/trích trước dịch vụ | 1.100.000 |
| Ghi hóa đơn khớp | Khoản trung gian/trích trước dịch vụ | Phải trả VC-02 | 1.100.000 |

Sau hai giai đoạn, chi phí ròng là 1.100.000, không phải 2.200.000. Khoản trung gian của phần này được tất toán theo mô hình đang dùng; phải trả VC-02 là 1.100.000 vì chưa thanh toán.

Nếu hệ thống dùng một trình tự ghi nhận khác, thu thập các bút toán thực tế rồi chứng minh cùng kết quả ròng. Không cố tạo các dòng minh họa trên để bắt sandbox giống đề. Chênh lệch giá, thuế hoặc tỷ giá không thuộc ca chính nên không được dùng để giải thích một sai lệch vô căn cứ.

### 6.2. Tách ba khối giá trị của TM-08

| Khối nghiệp vụ | Giá trị kiểm soát cuối ca | Quy tắc |
|---|---:|---|
| Tồn HH-08, gồm phân bổ cước mua | 3.300.000 | 30 chiếc × 110.000 |
| Giá vốn thuần sau trả hàng | 7.700.000 | 70 chiếc × 110.000 |
| Cước giao khách VC-02 | 1.100.000 | Hai dịch vụ vận tải đã được chấp nhận |

Cước mua IN-08 của VC-01 là 1.000.000, phân bổ cho 100 chiếc, làm giá mỗi chiếc tăng 10.000. Cước VC-02 là khoản khác. Nhầm hai nhà cung cấp hoặc hai bản chất cước sẽ làm sai tồn, giá vốn và kết quả dù tổng tiền vẫn có vẻ hợp lý.

Doanh thu thuần sau trả 5 chiếc là 11.200.000; lãi gộp 3.500.000. Sau cước bán 1.100.000, kết quả phần giao dịch mẫu còn 2.400.000. Đây là phép kiểm soát theo giả định của đề, không phải một báo cáo tài chính đầy đủ của doanh nghiệp.

### 6.3. FI và CO không phải hai chi phí cộng dồn

Nếu một chi phí 1.100.000 được nhìn thấy ở tài khoản FI và ở một đối tượng CO, phải xác định đó là hai biểu diễn của cùng nguồn hay hai nghiệp vụ riêng. Kiểm tra reference, chứng từ gốc và thời điểm trước khi cộng.

Khi một dòng được phân bổ tiếp, cần xem số ròng tại nguồn và đích theo phạm vi báo cáo. Không cộng một lần tại cost center nguồn, một lần tại đích rồi kết luận doanh nghiệp chịu 2.200.000 cước.

## 7. Bài thực hành: dựng hồ sơ bằng chứng, chưa xem phần tự đối chiếu

### Đầu vào

Sử dụng ca TM-08 trong mục 2, quy tắc giá mục 5 và các quy ước VND, không thuế. Có hai delivery 50 và 25 chiếc; mỗi chiếc 1 kg; hai FO thuộc VC-02. Khách trả 5 chiếc nhưng không có dữ liệu dịch vụ thu hồi tính phí. Hóa đơn đề nghị 1.150.000 chứa một phụ phí lặp 50.000; chỉ chấp nhận bản điều chỉnh đúng quy tắc.

Giả định kế toán của nhánh bài tập là ghi chi phí khi dịch vụ được chấp nhận, hóa đơn đến sau khớp khoản đó. Chưa chi tiền cho VC-02.

### Yêu cầu A — Lập đồ thị truy vết

1. Vẽ hai nhánh DL-81 và DL-82 qua chứng từ kho, FO, FSD, chứng từ mua dịch vụ, hóa đơn và FI/CO.
2. Ghi khóa thực tế nếu sandbox có; nếu chỉ giải trên giấy, đánh dấu “chưa có ID hệ thống”.
3. Chỉ ra nơi có thể có quan hệ nhiều–nhiều hoặc gom chứng từ; không mặc định hai FO phải có hai PO.
4. Truy ngược từ giá trị của FO-82 về lượng hàng và phiếu xuất.

### Yêu cầu B — Tính và xử lý hóa đơn

1. Tính phí cố định, phí tải và phụ phí từng chuyến.
2. Ghi giá trị đề nghị, phần sai, giá trị được chấp nhận.
3. Đề xuất bằng chứng giữ lại để người khác biết vì sao không chấp nhận 1.150.000.
4. Mô tả cách kiểm tra bản gửi lại cùng hóa đơn không tạo thêm công nợ.

### Yêu cầu C — Đối chiếu lượng và thời gian

1. Tính tồn theo từng HU sau RT-08.
2. Tính chênh lệch giờ xuất thực và giờ ERP nhận DL-82.
3. Giải thích tại sao ngày nhận thông tin không tạo FO mới.
4. Nêu vì sao RT-08 không tự thay trọng lượng tính cước giao từ 75 xuống 70 kg.

### Yêu cầu D — Đối chiếu kế toán

1. Viết các bước ghi nhận minh họa theo giả định hai giai đoạn.
2. Tính chi phí ròng, phải trả VC-02 và tiền đã chi cho VC-02.
3. Kiểm tra ảnh hưởng tới tồn HH-08 và kết quả phần giao dịch mẫu.
4. Nêu dữ liệu cần bổ sung trước khi kết luận một account assignment cụ thể là đúng.

Không điền “đã chạy PASS” chỉ từ việc tự tính đúng. Nếu không có sandbox, đầu ra là hồ sơ dự kiến và danh sách bằng chứng cần kiểm tra.

## 8. Tự đối chiếu

### 8.1. Lượng và tải

- Xuất DL-81: 50 chiếc, 50 kg.
- Xuất DL-82: 25 chiếc, 25 kg.
- Tổng hàng giao ban đầu: 75 chiếc, 75 kg.
- Tồn sau giao: 25 chiếc; nhận lại 5 thì tồn cuối 30.
- Ba HU cuối: 10, 15 và 5 chiếc, không nhập lẫn kiện trả vào HU-82.
- Gửi lại tác vụ lấy DL-82 không làm tổng xuất lên 100 chiếc.
- Phiếu DL-82 về ERP muộn 23 giờ; ngày xuất thực vẫn 11/06 theo đề.

### 8.2. Cước

```text
FO-81 = 200.000 + 50 × 8.000 + 50.000 = 650.000
FO-82 = 200.000 + 25 × 8.000 + 50.000 = 450.000
Tổng hợp lệ = 1.100.000
Đề nghị ban đầu = 1.150.000
Phụ phí bị loại = 50.000
```

Trả 5 chiếc không làm phép tính này tự biến thành 70 × 8.000 cộng hai phí cố định. Cơ sở đề là hai lượt đã thực giao 50 và 25 kg; chưa có thỏa thuận giảm cước vì khách trả hàng.

### 8.3. Chi phí, công nợ và tiền

- Chi phí bán hàng ròng: 1.100.000.
- Phải trả VC-02 sau hóa đơn hợp lệ: 1.100.000.
- Tiền đã trả cho VC-02 trong ca: 0.
- Không ghi nhận thêm 1.100.000 chi phí chỉ vì invoice verification hoàn thành.
- Giá trị tồn HH-08 vẫn 3.300.000; giá vốn thuần vẫn 7.700.000.
- Kết quả sau cước bán: 11.200.000 − 7.700.000 − 1.100.000 = 2.400.000.

Khoản VC-01 đã được thanh toán trong nhánh PAY-08 là cước mua, không phải chứng cứ VC-02 cũng được thanh toán. Không lấy tổng chi ngân hàng của ca để xóa khoản phải trả của một nhà cung cấp khác.

### 8.4. Một liên kết đúng cần cả khóa và nội dung

Ví dụ với FO-82, bộ bằng chứng tối thiểu phải giải thích được:

```text
DL-82 / item HH-08
  ↔ chứng từ kho và lượng thực xuất 25 chiếc
  ↔ FO-82 / VC-02 / tải 25 kg
  ↔ dòng cước hợp lệ 450.000
  ↔ phần quyết toán và nghiệm thu tương ứng
  ↔ phần hóa đơn, công nợ và chi phí được đối chiếu
```

Không bắt buộc tất cả lớp đều có cùng số dòng hay cùng số chứng từ. Bắt buộc phần giá trị 450.000 được giải thích một lần, không mất nguồn và không chồng lặp với phần 650.000.

## 9. Các phép thử âm độc lập

Đặt lại dữ liệu sau mỗi phép thử. Không cộng sai lệch cố ý vào ca chuẩn.

| Mã thử | Lỗi đưa vào | Kết quả cần quan sát |
|---|---|---|
| T01 | Gửi lại xác nhận lấy 25 chiếc cùng mã tác vụ | Không thêm xuất kho hoặc lượng giao |
| T02 | Nhận lại phiếu DL-82 ngày 12/06 | Gắn chuyến FO-82 hiện có, giữ ngày xuất thực |
| T03 | Tính phụ phí thứ ba 50.000 | Sai lệch được nhận diện; không duyệt tổng 1.150.000 |
| T04 | Gửi lại yêu cầu chuyển FSD sau mất phản hồi | Tra trạng thái/khóa gốc trước; không tạo đối tượng mới tùy tiện |
| T05 | Nhập lại cùng hóa đơn ngoài của VC-02 | Kiểm soát bản trùng hoạt động theo cấu hình; công nợ không tăng |
| T06 | Hạch toán cước giao vào tồn HH-08 | Bị phát hiện vì trái giả định; tồn cuối không được tăng theo cước bán |
| T07 | Cộng FI và CO như hai chi phí | Báo cáo đối chiếu phải chỉ ra cùng nguồn và loại cộng trùng |
| T08 | RT-08 được gửi lại | Không thêm HU trả hàng, phiếu giảm hoặc dịch vụ vận tải |
| T09 | Trỏ hóa đơn vào PO/FSD không thuộc FO-82 | Bị phát hiện bằng reference và phạm vi dịch vụ, không chỉ tổng tiền |
| T10 | Tạo hóa đơn mới trong khi bản sai đã ghi sổ chưa xử lý | Dừng; dùng quy trình sửa có phê duyệt, đối chiếu ròng trước khi tiếp tục |

T05 không có nghĩa mọi hệ thống tự chặn theo cùng một tập trường. Ghi cấu hình kiểm tra trùng thực tế và thử có kiểm soát trên sandbox; nếu thiếu kiểm soát, báo lỗi thiết kế thay vì tuyên bố đã an toàn.

Ở T04, không dùng “không thấy màn hình MM” làm bằng chứng chắc chắn chưa ghi nhận. Có thể hệ thống đích đã xử lý nhưng phản hồi chưa tới. Truy reference và trạng thái đích trước mọi hành động có nguy cơ tạo lặp.

## 10. Xử lý lệch: tìm đúng lớp trước khi sửa

### Có hàng xuất nhưng không thấy FO

Kiểm tra relevance cho TM, reference delivery/item, nguồn dữ liệu và lỗi đồng bộ. Không tạo chuyến theo trí nhớ của người dùng để lấp khoảng trống. Một nhu cầu chưa được lập kế hoạch khác với một FO đã có nhưng reference chưa hiển thị.

### Có FO nhưng FSD chưa chuyển thành công

Kiểm tra điều kiện thực hiện, dữ liệu carrier, cước, account assignment và lỗi chuyển theo mô hình đã chọn. Tạo FSD chỉ chứng minh có đối tượng TM; cần trạng thái/chứng từ đích để chứng minh MM đã nhận.

### MM có dịch vụ nhưng hóa đơn lệch

So từng thành phần và phạm vi, không chỉ tổng. Có thể tổng 1.100.000 vẫn sai vì lấy thừa một khoản và bỏ một khoản khác. Với ca này, phải giải thích được cả 650.000 và 450.000 cùng phụ phí bị loại.

### Hóa đơn đúng nhưng chi phí gấp đôi

Truy các bút toán nghiệm thu, trích trước, invoice và điều chỉnh. Xác định dòng nào đối ứng khoản trung gian, dòng nào thực sự làm tăng chi phí. Không xóa bừa dòng đã ghi; chuyển cho người có thẩm quyền xử lý theo quy trình được duyệt.

### Chi phí đúng nhưng không nối được về delivery

Đó vẫn là thiếu hồ sơ truy vết. Khôi phục mapping reference hoặc bằng chứng phân bổ. Một con số đúng không thay thế được khả năng chứng minh dịch vụ phục vụ delivery nào và không bị tính trùng.

## 11. Tiêu chí nghiệm thu hồ sơ

Chỉ kết luận phần thực hành đã kiểm chứng khi có đủ bằng chứng tương ứng với phạm vi thực sự đã chạy:

- Hai delivery nối đúng hồ sơ kho và hai FO, không tăng lượng do thông điệp lặp.
- Tải thực giao 50 và 25 kg giải thích được hai khoản cước 650.000 và 450.000.
- Bản đề nghị 1.150.000 và khoản điều chỉnh 50.000 có dấu vết rõ.
- Các phần FSD, PO/SES hoặc đối tượng tương đương bao phủ đúng dịch vụ, không quyết toán chồng.
- Hóa đơn hợp lệ nối được về dịch vụ và kết quả hạch toán, không nhầm AR-08 với hóa đơn VC-02.
- Chi phí ròng 1.100.000, phải trả VC-02 1.100.000, chưa trả tiền.
- Cước bán không đi vào tồn 3.300.000 hoặc làm thay đổi giá vốn 7.700.000 trái giả định.
- Ít nhất một đường truy ngược từ FI/CO về FO-82 và DL-82 được trình bày đầy đủ.
- Các nhánh thử được đặt lại và ghi riêng, không trộn với kết quả chuẩn.

Nếu chỉ hoàn thành bài trên giấy, ghi “đã đối chiếu phép tính và mô hình dự kiến; chưa chạy SAP”. Nếu đã chạy một phần sandbox, ghi rõ phần nào, release nào và bằng chứng nào còn thiếu. Không dùng trạng thái hoàn thành tài liệu học làm kết luận nghiệp vụ đã được nghiệm thu.

## 12. Tài liệu SAP chính thức

Các tài liệu sau dùng để đối chiếu mô hình của đúng release; dữ liệu và phép tính TM-08 trong bài là giả lập độc lập:

- [Example Process: Delivery- and Order-Based Planning (Outbound)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/9e4c7843349e4fec94eace1636f70f10.html): điểm nối giữa delivery, EWM và lập kế hoạch TM.
- [Creating Freight Settlement Documents](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/creating-freight-settlement-documents): vai trò FSD và khả năng quyết toán riêng hoặc gộp.
- [Integration: Invoice Processing (MM-IV/SD-BIL) with TM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/8a0c5d09a7794ae6938f9c8184f4251f.html): dữ liệu TM làm cơ sở kiểm tra hóa đơn trong MM.
- [Posting of Allocated Freight Costs](https://help.sap.com/docs/SAP_S4HANA_CLOUD/61e246f4b34c4e1790d8b7651c0b40a8/9265b145e72b4a3caddc5419756e75d0.html): một mô hình ghi nhận và phân bổ cước của Public Edition, cần chọn đúng phiên bản trước khi áp dụng.
