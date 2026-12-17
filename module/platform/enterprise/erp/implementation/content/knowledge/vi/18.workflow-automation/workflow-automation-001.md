# Chuyển ma trận phê duyệt thành điều kiện workflow có thể thử nghiệm theo giá trị, tiền tệ và đơn vị

## 1. Mục tiêu và bối cảnh

Trong dự án **ERP_IMPLEMENTATION**, ma trận phê duyệt thường được mô tả trong quy chế mua hàng, ngân sách, chi phí hoặc phân quyền: giao dịch dưới một ngưỡng do trưởng bộ phận duyệt, giao dịch lớn hơn cần giám đốc, giao dịch đặc biệt cần Finance hoặc ban điều hành. Để đưa quy định đó vào ERP, nhóm triển khai phải chuyển từng dòng ma trận thành **điều kiện có thể đánh giá bằng dữ liệu, xác định người duyệt, kiểm thử được và lưu dấu vết**.

Một bảng có các cột “giá trị”, “tiền tệ” và “đơn vị” chưa đủ nếu không định nghĩa cách tính giá trị, quy đổi tiền tệ, xử lý đơn vị tính, xác định phạm vi pháp nhân/đơn vị tổ chức và quy tắc tại ngưỡng. Nếu PO 49.999.999 VND đi một tuyến nhưng PO 50.000.000 VND lại đi tuyến khác, workflow phải xử lý chính xác điểm biên. Nếu một yêu cầu mua được nhập bằng USD nhưng hạn mức phê duyệt được quy định bằng VND, hệ thống cần biết tỷ giá nào được dùng, tại thời điểm nào và làm tròn ra sao. Nếu cùng một số tiền nhưng thuộc hai pháp nhân hoặc hai trung tâm chi phí có ma trận khác nhau, không thể áp dụng một tuyến duyệt chung.

Bài học này hướng dẫn cách chuyển ma trận phê duyệt thành **decision table**, quy tắc tính toán và luồng trạng thái. Bài tập trung vào workflow mua hàng làm ví dụ, nhưng nguyên tắc có thể áp dụng cho đề nghị chi, hợp đồng, hóa đơn, điều chỉnh ngân sách hoặc các giao dịch cần phê duyệt trong ERP.

Sau bài học, người học có thể:

- Phân biệt hạn mức theo giá trị, tiền tệ, pháp nhân, đơn vị tổ chức và đơn vị tính hàng hóa.
- Chuẩn hóa dữ liệu đầu vào trước khi đánh giá ngưỡng.
- Chuyển ma trận chính sách thành các điều kiện không chồng lấn, không có khoảng trống.
- Thiết kế thứ tự và kết hợp nhiều cấp phê duyệt, quyền thay thế và phân tách nhiệm vụ.
- Xử lý thay đổi giá trị, tiền tệ, đơn vị, tỷ giá và dòng hàng sau khi đã gửi duyệt.
- Viết test case cho giá trị dưới ngưỡng, đúng ngưỡng, trên ngưỡng, nhiều tiền tệ và nhiều đơn vị.
- Tạo bằng chứng SIT/UAT và kiểm soát thay đổi ma trận sau khi workflow đã vận hành.

## 2. Bắt đầu từ chính sách phê duyệt đã được phê duyệt

Workflow không phải nơi tự đặt hạn mức. Trước khi cấu hình, phải có **nguồn chính sách chính thức**, phạm vi áp dụng, ngày hiệu lực và người có thẩm quyền phê duyệt.

Một ma trận mẫu dùng trong bài:

| Giá trị giao dịch đã chuẩn hóa | Tuyến phê duyệt minh họa |
| --- | --- |
| Dưới 50.000.000 VND | Trưởng bộ phận yêu cầu |
| Từ 50.000.000 đến dưới 200.000.000 VND | Trưởng bộ phận, sau đó Giám đốc chức năng |
| Từ 200.000.000 VND trở lên | Trưởng bộ phận, Giám đốc chức năng, sau đó Giám đốc tài chính hoặc cấp được ủy quyền |

Các con số chỉ là **giả định đào tạo**, không phải khuyến nghị hạn mức cho doanh nghiệp. Trong thực tế cần xác nhận ma trận theo loại giao dịch, pháp nhân, nhóm hàng, nguồn ngân sách, rủi ro, chính sách mua hàng và quy chế ủy quyền.

### 2.1. Mỗi dòng ma trận cần có đủ điều kiện

Một dòng ma trận triển khai được nên có:

- **Transaction type:** PR, PO, hợp đồng, expense, invoice hoặc loại chứng từ khác.
- **Legal entity/company:** pháp nhân áp dụng.
- **Organizational scope:** đơn vị, phòng ban, cost center, purchasing organization hoặc phạm vi khác.
- **Category/risk class:** nhóm hàng, dịch vụ, chi phí hoặc loại rủi ro nếu chính sách phân biệt.
- **Value basis:** giá trị nào được dùng để so ngưỡng.
- **Currency basis:** tiền tệ gốc, tiền tệ chuẩn hóa và quy tắc tỷ giá.
- **Unit basis:** đơn vị tổ chức và/hoặc đơn vị đo lường có liên quan.
- **Threshold operator:** nhỏ hơn, nhỏ hơn hoặc bằng, lớn hơn hoặc bằng.
- **Approval chain:** vai trò duyệt, thứ tự và điều kiện song song/tuần tự.
- **Effective date:** ngày bắt đầu/kết thúc hiệu lực.
- **Exception:** trường hợp khẩn cấp, vượt ngân sách, xung đột quyền hoặc thiếu người duyệt.

### 2.2. Không cấu hình từ bảng chính sách thiếu định nghĩa

Nếu quy chế chỉ ghi “giao dịch lớn cần giám đốc duyệt” nhưng không định nghĩa “lớn” là giá trị trước thuế hay sau thuế, tổng giá trị PO hay giá trị từng dòng, nhóm triển khai phải đưa ra câu hỏi cho chủ chính sách. Không tự chọn cách tính để hoàn thành cấu hình.

## 3. Phân biệt ba chiều “giá trị, tiền tệ và đơn vị”

Từ “đơn vị” trong ma trận có thể mang hai nghĩa khác nhau; cần ghi rõ để tránh thiết kế sai.

1. **Đơn vị tổ chức/pháp nhân:** công ty, business unit, phòng ban, cost center, purchasing organization hoặc địa điểm có thẩm quyền riêng. Đây là chiều xác định **ma trận nào áp dụng và ai có quyền duyệt**.
2. **Đơn vị tính hàng hóa (UoM):** chiếc, hộp, thùng, kg, lít, giờ hoặc mét. Đây là chiều giúp xác định **số lượng và giá trị dòng hàng**. Một số chính sách còn đặt hạn mức theo số lượng hoặc loại đơn vị.
3. **Giá trị giao dịch:** số tiền cần dùng để so sánh với hạn mức, sau khi xác định phạm vi dòng hàng, thuế, chiết khấu, cước và các thành phần theo chính sách.
4. **Tiền tệ:** đơn vị tiền của chứng từ và tiền tệ dùng trong ma trận. Cần quy đổi theo quy tắc đã duyệt nếu hai loại khác nhau.

Không được gộp các chiều này thành một trường “unit” mơ hồ. Trong data model nên có trường riêng như `legal_entity_id`, `department_id`, `cost_center_id`, `transaction_currency`, `approval_currency`, `quantity`, `uom_code` và `normalized_value`.

## 4. Xác định giá trị nào được đem so ngưỡng

Trước khi viết điều kiện, phải định nghĩa **approval basis amount**. Với PO, có thể là tổng giá trị cam kết mua theo một trong các cách:

- Tổng trước thuế của các dòng hàng.
- Tổng sau chiết khấu nhưng trước thuế.
- Tổng phải trả gồm thuế, cước và phụ phí.
- Tổng giá trị hợp đồng hoặc giá trị cam kết tối đa trong toàn kỳ.
- Giá trị từng đợt/đơn hàng nếu chính sách cho phép xét riêng.

Các cách này có thể dẫn đến tuyến phê duyệt khác nhau. Ví dụ PO có giá trị hàng 48 triệu và thuế/phí 5 triệu. Nếu ngưỡng 50 triệu tính theo tổng sau thuế, giao dịch thuộc tuyến cao hơn; nếu tính trước thuế, nó thuộc tuyến thấp hơn. **Chính sách phải chỉ rõ cơ sở tính.**

### 4.1. Mẫu định nghĩa giá trị cho PO

Giả định quy chế đào tạo quy định:

- Cộng tổng giá trị các dòng PO sau chiết khấu dòng.
- Cộng phụ phí mua hàng được tính vào cam kết.
- Không gồm VAT được khấu trừ.
- Không trừ khoản thanh toán trước.
- Dùng tổng giá trị PO sau điều chỉnh đã được phê duyệt.

Công thức minh họa:

```text
Line net value = Quantity × Unit price - Line discount
Approval basis = Sum(Line net value) + Included charges
Normalized value = Approval basis converted to approval currency
```

Đây chỉ là một ví dụ. Nếu quy chế dùng tổng phải trả hoặc giá trị hợp đồng tối đa, công thức phải thay theo quyết định của Finance/Procurement.

### 4.2. Cấp xét ngưỡng

Cần quyết định ngưỡng được áp dụng cho:

- **Toàn chứng từ:** tổng giá trị PO hoặc hợp đồng.
- **Từng dòng:** giá trị mỗi mặt hàng/dịch vụ.
- **Tổng cam kết liên quan:** nhiều đơn hàng cùng hợp đồng, dự án, nhà cung cấp hoặc yêu cầu mua.
- **Giá trị thay đổi:** phần tăng/giảm so với giá trị đã duyệt hoặc giá trị lũy kế sau sửa đổi.

Nếu chỉ xét từng dòng, người dùng có thể tách một giao dịch thành nhiều dòng nhỏ để tránh cấp duyệt cao hơn. Nếu chính sách yêu cầu xét tổng cam kết, workflow cần dữ liệu liên kết để cộng đúng phạm vi.

## 5. Chuẩn hóa tiền tệ và tỷ giá

### 5.1. Vì sao không so sánh số tiền danh nghĩa giữa các tiền tệ?

50.000.000 VND, 50.000 USD và 50.000 EUR không có cùng giá trị. Không thể dùng một điều kiện đơn giản `amount >= 50,000,000` cho mọi chứng từ nếu amount giữ nguyên số tiền theo tiền tệ giao dịch.

Có hai cách thiết kế phổ biến:

1. **Quy đổi về tiền tệ chuẩn của ma trận:** ví dụ hạn mức tập đoàn tính bằng VND; mọi chứng từ được quy đổi về VND theo tỷ giá được phê duyệt.
2. **Ma trận riêng theo tiền tệ:** mỗi tiền tệ có ngưỡng riêng, được Finance xác nhận và quản trị ngày hiệu lực.

Cách thứ nhất dễ quản lý khi doanh nghiệp có nhiều tiền tệ nhưng cần chính sách tỷ giá rõ. Cách thứ hai có thể phù hợp nếu quy chế và hoạt động của pháp nhân đặt hạn mức riêng bằng đồng tiền địa phương. Không được trộn hai cách trong cùng một workflow mà không chỉ rõ ưu tiên.

### 5.2. Các thuộc tính tỷ giá bắt buộc

| Thuộc tính | Câu hỏi cần chốt |
| --- | --- |
| Source currency | Chứng từ được lập bằng tiền nào? |
| Approval currency | Ngưỡng được quy định bằng tiền nào? |
| Rate type | Dùng tỷ giá mua, bán, trung bình, tỷ giá nội bộ hay loại khác? |
| Rate source | Nguồn tỷ giá nào được Finance phê duyệt? |
| Rate date | Ngày chứng từ, ngày tạo, ngày gửi duyệt hay ngày cam kết? |
| Effective date | Tỷ giá có hiệu lực vào thời điểm nào? |
| Precision | Lưu bao nhiêu chữ số thập phân? |
| Rounding | Làm tròn ở từng dòng hay sau khi cộng tổng? |
| Snapshot | Tỷ giá nào được lưu cùng lần gửi duyệt để tái lập quyết định? |
| Re-evaluation | Khi sửa chứng từ hoặc gửi duyệt lại, có tính lại tỷ giá không? |

Ví dụ giả định: ma trận dùng VND, PO là 2.000 USD, tỷ giá chính sách là 25.000 VND/USD tại ngày được chọn.

```text
Normalized value = 2,000 × 25,000
                  = 50,000,000 VND
```

Theo ma trận mẫu, giá trị đúng 50 triệu thuộc tuyến bắt đầu từ 50 triệu, tức cần Trưởng bộ phận và Giám đốc chức năng.

### 5.3. Lưu tỷ giá và kết quả quy đổi

Khi gửi duyệt, nên lưu snapshot:

- Số tiền gốc và tiền tệ gốc.
- Tỷ giá, loại tỷ giá, nguồn và ngày tỷ giá.
- Tiền tệ chuẩn và giá trị sau quy đổi.
- Quy tắc làm tròn.
- Ngày/giờ tính và phiên bản chính sách.

Nếu chỉ lưu giá trị quy đổi mà không lưu tỷ giá, sau này không thể giải thích tại sao giao dịch đi vào tuyến phê duyệt đó. Nếu tỷ giá thay đổi sau khi gửi duyệt, phải xác định workflow giữ snapshot cũ hay đánh giá lại theo chính sách.

### 5.4. Làm tròn và ngưỡng biên

Không để mỗi môi trường tính theo một cách. Ví dụ một phép quy đổi cho ra 49.999.999,995 VND. Nếu hệ thống A làm tròn lên 50.000.000 còn hệ thống B cắt phần thập phân thành 49.999.999, kết quả route khác nhau.

Chính sách phải quy định độ chính xác và thời điểm làm tròn. Một cách thường dùng là giữ độ chính xác tỷ giá theo chuẩn, tính tổng chính xác, rồi làm tròn một lần tới đơn vị tiền tệ chuẩn trước khi so ngưỡng. Tuy nhiên, cần xác nhận cách này với Finance và khả năng của hệ thống.

## 6. Chuẩn hóa đơn vị tính và số lượng

Đơn vị tính không thay thế tiền tệ. Nó ảnh hưởng đến phép tính số lượng × đơn giá và có thể là điều kiện bổ sung trong chính sách.

### 6.1. Quy đổi UoM trước khi tính giá trị dòng

Giả định HH-08 có đơn vị tồn kho là **chiếc**, nhà cung cấp báo giá theo **thùng**, 1 thùng = 12 chiếc. PO đặt 10 thùng, đơn giá 1.200.000 VND/thùng.

```text
Quantity in base UoM = 10 thùng × 12 chiếc/thùng
                     = 120 chiếc
Line value = 10 × 1,200,000
           = 12,000,000 VND
Equivalent base price = 12,000,000 / 120
                      = 100,000 VND/chiếc
```

Workflow không được lấy số lượng 10 rồi nhân với đơn giá 100.000 VND/chiếc. Nó phải biết đơn giá gắn với UoM nào và dùng đúng cặp quantity/UoM–price/UoM. Nếu có quy đổi theo đóng gói, trọng lượng hoặc hiệu lực, cần dùng đúng hệ số đã được chủ dữ liệu phê duyệt.

### 6.2. Khi nào UoM là điều kiện phê duyệt?

Thông thường giá trị tiền tệ quyết định cấp duyệt; tuy nhiên, chính sách có thể đặt thêm quy tắc:

- Mua trên 5.000 kg nguyên liệu cần thêm phê duyệt chất lượng hoặc vận hành.
- Mua hóa chất theo lít vượt ngưỡng cần kiểm soát an toàn.
- Dịch vụ theo giờ vượt một số giờ cần phê duyệt quản lý nhân lực.
- Hàng theo serial/thiết bị chuyên dụng cần phê duyệt kỹ thuật bất kể giá trị.

Đây là **điều kiện nghiệp vụ bổ sung**, không được tự thay đổi quy tắc tiền tệ. Ví dụ giao dịch 20 triệu có thể dưới ngưỡng tiền nhưng vẫn cần phê duyệt kỹ thuật vì thuộc nhóm hàng kiểm soát.

### 6.3. Các trường dữ liệu cần có

- Số lượng trên chứng từ.
- Đơn vị tính của số lượng.
- Đơn giá và đơn vị tính của đơn giá.
- Hệ số quy đổi và phiên bản quy đổi.
- Số lượng chuẩn nếu cần.
- Giá trị dòng sau tính toán.
- Cờ kiểm soát theo loại hàng/đơn vị nếu chính sách yêu cầu.

Không cho phép workflow tự đoán quy đổi khi mã đơn vị không tồn tại hoặc hệ số không có hiệu lực. Trường hợp thiếu mapping phải bị giữ để xử lý dữ liệu, không tự chạy tuyến duyệt dựa trên một giá trị sai.

## 7. Xác định phạm vi đơn vị tổ chức áp dụng ma trận

Một ma trận có thể khác theo pháp nhân, vùng, bộ phận hoặc nguồn ngân sách. Do đó, workflow cần xác định đúng **context** trước khi đánh giá số tiền.

Ví dụ:

| Phạm vi | Ma trận có thể áp dụng |
| --- | --- |
| TM01 – pháp nhân thương mại | Ngưỡng mua hàng theo chính sách TM01 |
| TM02 – pháp nhân sản xuất | Ngưỡng mua nguyên liệu và thiết bị riêng |
| Cost center CC-110 | Người duyệt là Trưởng kinh doanh vùng |
| Cost center CC-220 | Người duyệt là Trưởng nhà máy |
| Purchasing organization M01 | Tuyến phê duyệt theo nhóm mua tập trung |
| Dự án CAPEX | Có thêm Finance/Investment Committee theo loại chi phí |

Nếu một giao dịch thuộc nhiều phạm vi, phải có quy tắc chọn hoặc kết hợp. Ví dụ mua CAPEX của TM02 có thể cần cả người duyệt theo pháp nhân lẫn hội đồng đầu tư. Không nên chọn ngẫu nhiên một dòng ma trận đầu tiên khớp dữ liệu.

### 7.1. Xác định ưu tiên và kết hợp ma trận

Một thứ tự tham chiếu có thể là:

1. Quy tắc bắt buộc theo pháp nhân hoặc quy định pháp lý.
2. Quy tắc theo loại giao dịch/rủi ro (CAPEX, hàng kiểm soát, hợp đồng dài hạn).
3. Quy tắc theo đơn vị ngân sách/cost center.
4. Quy tắc hạn mức chung của tổ chức.
5. Tuyến thay thế/escalation khi không xác định được người duyệt.

Thứ tự này chỉ là mẫu kiến trúc. Chủ chính sách phải xác nhận liệu các tuyến được **kết hợp tuần tự, song song hay tuyến cao nhất thay thế tuyến thấp hơn**. Không tự giả định rằng “lấy cấp cao nhất” luôn đáp ứng mọi yêu cầu; một giao dịch có thể cần cả phê duyệt nghiệp vụ và kiểm soát tài chính độc lập.

## 8. Chuyển ma trận thành decision table

Decision table giúp biến câu chữ chính sách thành điều kiện có thể kiểm thử. Mỗi hàng phải rõ điều kiện đầu vào và kết quả. Điều kiện nên không chồng lấn hoặc có thứ tự ưu tiên được định nghĩa.

### 8.1. Decision table theo giá trị chuẩn hóa

Giả định áp dụng cho PO thường, pháp nhân TM01, tiền tệ chuẩn VND:

| Rule ID | Điều kiện giá trị chuẩn hóa | Điều kiện khác | Kết quả tuyến |
| --- | --- | --- | --- |
| AP-01 | 0 < V < 50.000.000 | Loại PO thường, TM01 | Trưởng bộ phận |
| AP-02 | 50.000.000 ≤ V < 200.000.000 | Loại PO thường, TM01 | Trưởng bộ phận → Giám đốc chức năng |
| AP-03 | V ≥ 200.000.000 | Loại PO thường, TM01 | Trưởng bộ phận → Giám đốc chức năng → CFO |
| AP-04 | Giá trị không hợp lệ hoặc thiếu tiền tệ/tỷ giá | Bất kỳ | Chặn gửi duyệt, trả lỗi dữ liệu |
| AP-05 | Cost center hoặc pháp nhân không có ma trận hiệu lực | Bất kỳ | Chuyển xử lý cấu hình, không tự chọn tuyến mặc định |

V là giá trị đã chuẩn hóa theo chính sách. Với chứng từ bằng 0 hoặc âm, cần quy định riêng (ví dụ PO không được âm; credit note/điều chỉnh dùng workflow khác).

### 8.2. Decision table theo phạm vi đơn vị

| Rule ID | Pháp nhân | Đơn vị tổ chức | Nhóm giao dịch | Tuyến bổ sung |
| --- | --- | --- | --- | --- |
| ORG-01 | TM01 | CC-110 | PO thường | Trưởng kinh doanh vùng |
| ORG-02 | TM01 | CC-220 | PO thường | Trưởng nhà máy |
| ORG-03 | TM02 | Tất cả cost center | CAPEX | Finance + cấp đầu tư |
| ORG-04 | Không xác định | Bất kỳ | Bất kỳ | Chặn và chuyển Data Steward/Finance |

Phải xác định quan hệ giữa bảng giá trị và bảng phạm vi. Ví dụ, tuyến giá trị có thể chạy trước rồi tuyến theo cost center bổ sung người duyệt, hoặc mỗi tổ hợp pháp nhân–loại giao dịch có một decision table riêng. Hãy ghi rõ **combinational rule** để không tạo kết quả mơ hồ.

### 8.3. Bảo đảm không có khoảng trống và không chồng lấn

Kiểm tra:

- Tất cả khoảng giá trị hợp lệ đều thuộc một rule.
- Điểm biên chỉ thuộc đúng một khoảng theo toán tử.
- Các rule không có hai kết quả mâu thuẫn cùng áp dụng.
- Giá trị thiếu/không hợp lệ không rơi vào nhánh thấp nhất.
- Pháp nhân, đơn vị, loại giao dịch và tiền tệ luôn được xác định trước khi route.
- Có default behavior an toàn: giữ chờ hoặc chặn khi không tìm được ma trận.

## 9. Thiết kế thuật toán định tuyến workflow

Một luồng tham chiếu:

```mermaid
flowchart TD
    A["Người dùng gửi PR/PO"] --> B["Validate dữ liệu bắt buộc"]
    B --> C{"Pháp nhân, đơn vị, loại giao dịch hợp lệ?"}
    C -->|Không| X["Chặn gửi duyệt và trả lỗi dữ liệu"]
    C -->|Có| D["Tính giá trị theo value basis"]
    D --> E["Chuẩn hóa UoM và tính giá trị dòng"]
    E --> F["Quy đổi về approval currency"]
    F --> G["Lưu snapshot tỷ giá và giá trị"]
    G --> H["Tìm decision table theo effective date và scope"]
    H --> I{"Có đúng một kết quả hợp lệ?"}
    I -->|Không| Y["Giữ chờ cấu hình / xử lý ngoại lệ"]
    I -->|Có| J["Tạo approval tasks theo thứ tự"]
    J --> K["Người duyệt thực hiện quyết định"]
    K --> L{"Đã đủ tất cả phê duyệt?"}
    L -->|Không| M["Chờ người duyệt tiếp theo hoặc trả lại"]
    M --> K
    L -->|Có| N["Ghi nhận APPROVED và cho phép bước tiếp"]
```

### 9.1. Trình tự logic khuyến nghị

1. Kiểm tra loại chứng từ và trạng thái có được phép gửi duyệt.
2. Xác định pháp nhân, đơn vị tổ chức, cost center, loại giao dịch và ngày hiệu lực chính sách.
3. Xác thực tiền tệ, đơn vị tính, số lượng, đơn giá và các trường bắt buộc.
4. Tính giá trị theo đúng value basis.
5. Quy đổi UoM và tiền tệ theo quy tắc đã phê duyệt.
6. Tìm đúng decision table/ma trận có hiệu lực.
7. Kết hợp tuyến theo giá trị với tuyến bổ sung theo loại hàng/phạm vi nếu có.
8. Loại người duyệt không đủ quyền hoặc trùng người tạo theo SoD.
9. Tạo task theo thứ tự hoặc song song theo chính sách.
10. Lưu kết quả tính, rule ID, phiên bản ma trận, người duyệt và dấu thời gian.
11. Chỉ chuyển chứng từ sang bước tiếp theo khi đủ phê duyệt hợp lệ.

### 9.2. Pseudocode minh họa

```text
function routeApproval(document):
    assert document.status == "DRAFT"
    validateRequiredFields(document)

    scope = resolveScope(
        legalEntity,
        department,
        costCenter,
        purchasingOrganization,
        transactionType,
        effectiveDate
    )

    assert scope.hasExactlyOneApplicablePolicy()

    baseAmount = calculateApprovalBasis(document)
    assert baseAmount > 0

    normalizedAmount = convertCurrency(
        baseAmount,
        document.currency,
        scope.approvalCurrency,
        scope.rateType,
        scope.rateDate
    )

    normalizedAmount = applyApprovedRounding(normalizedAmount)

    rule = findThresholdRule(scope.policyVersion, normalizedAmount)
    approvals = combineAdditionalRules(rule, scope)

    validateApproverAssignments(approvals)
    assert noSelfApprovalConflict(approvals, document.createdBy)

    saveApprovalSnapshot(
        baseAmount,
        document.currency,
        normalizedAmount,
        scope.rate,
        scope.policyVersion,
        rule.id
    )

    createApprovalTasks(approvals)
    document.status = "PENDING_APPROVAL"
```

Đây là pseudocode giải thích logic, không phải API hay cú pháp của một ERP cụ thể. Hệ thống thực tế có thể dùng workflow designer, rules engine, BPMN/DMN hoặc cấu hình tương đương.

## 10. Thiết kế thứ tự, song song và điều kiện hoàn tất

Ma trận có thể quy định nhiều người duyệt. Cần chỉ rõ họ duyệt theo thứ tự hay đồng thời.

- **Sequential approval:** cấp sau chỉ nhận việc khi cấp trước duyệt.
- **Parallel approval:** nhiều vai trò nhận task đồng thời; cần quy tắc tất cả phải duyệt hay chỉ một người trong nhóm.
- **Conditional approval:** tuyến chỉ được thêm khi một điều kiện đúng, ví dụ CAPEX, hàng kiểm soát hoặc vượt hạn mức.
- **Escalation:** chuyển cấp khi quá hạn hoặc người duyệt vắng mặt theo chính sách.
- **Delegation:** người được ủy quyền chỉ có quyền trong phạm vi và thời gian hiệu lực.

Ví dụ, PO từ 200 triệu có thể yêu cầu Trưởng bộ phận → Giám đốc chức năng → CFO theo thứ tự. Kiểm soát an toàn có thể yêu cầu Finance và Security duyệt song song với tuyến nghiệp vụ nếu loại hàng có rủi ro. Điều kiện hoàn tất phải ghi rõ: **ALL approvals**, **ANY one within group**, hoặc quy tắc khác đã được phê duyệt.

### 10.1. Không dùng người duyệt không hợp lệ

Trước khi tạo task, kiểm tra:

- Người duyệt còn hoạt động và thuộc đúng phạm vi pháp nhân/đơn vị.
- Vai trò và hạn mức của người duyệt có hiệu lực tại thời điểm quyết định.
- Người tạo chứng từ không tự duyệt khi chính sách cấm.
- Người lập và người duyệt không vi phạm SoD.
- Người được ủy quyền có ngày bắt đầu/kết thúc hợp lệ.
- Nếu không tìm thấy người duyệt, workflow không tự chuyển tới bất kỳ người quản trị nào; phải dùng escalation được duyệt.

## 11. Xử lý thay đổi giá trị, tiền tệ và đơn vị sau khi gửi duyệt

Một PO có thể thay đổi sau khi được duyệt: thêm dòng hàng, tăng số lượng, đổi đơn giá, đổi tiền tệ hoặc đổi cost center. Workflow cần định nghĩa **khi nào phải đánh giá lại và những phê duyệt cũ có còn hiệu lực không**.

### 11.1. Thay đổi trước khi duyệt xong

Nếu chứng từ đang chờ duyệt bị sửa trường ảnh hưởng tuyến:

- Hủy hoặc đóng các task duyệt hiện tại theo quy tắc.
- Tính lại giá trị và tuyến.
- Ghi lý do, người sửa và giá trị trước/sau.
- Tạo task mới theo ma trận hiện hành hoặc phiên bản đã chốt theo chính sách.
- Thông báo cho người duyệt đã nhận task trước đó.

Không để một PO đang chờ duyệt 49 triệu được sửa thành 210 triệu nhưng vẫn giữ tuyến của giao dịch ban đầu.

### 11.2. Thay đổi sau khi đã duyệt

Chính sách có thể yêu cầu:

- **Reapproval toàn bộ:** khi giá trị/điều kiện thay đổi trọng yếu.
- **Approval theo phần tăng thêm:** chỉ phê duyệt mức tăng, nhưng phải kiểm soát tổng cam kết lũy kế.
- **Không cho sửa:** hủy và tạo chứng từ mới nếu đã có giao dịch phụ thuộc.
- **Change order:** dùng quy trình sửa đổi hợp đồng/PO riêng.

Ví dụ PO ban đầu 45 triệu được duyệt ở cấp trưởng bộ phận. Sau đó tăng thêm 10 triệu. Tổng mới 55 triệu thuộc tuyến cao hơn. Workflow phải đánh giá theo tổng giá trị sau sửa đổi, không chỉ nhìn phần tăng 10 triệu, trừ khi quy chế có cơ chế phê duyệt change order riêng.

### 11.3. Thay đổi tỷ giá hoặc ngày hiệu lực chính sách

Nếu tỷ giá thay đổi trong lúc chứng từ chờ duyệt, cần xác định snapshot tỷ giá có giữ nguyên không. Nếu chính sách thay đổi từ ngày 01/07 nhưng chứng từ được tạo ngày 28/06 và gửi duyệt ngày 02/07, phải xác định ngày áp dụng là ngày tạo, ngày gửi, ngày cam kết hay ngày phê duyệt. Không để hệ thống tự dùng ngày hiện tại mà không có quy định.

## 12. Chống lách hạn mức và kiểm soát tổng cam kết

Nếu chỉ xét từng PO độc lập, người dùng có thể chia một nhu cầu thành nhiều chứng từ dưới ngưỡng. Cần xác định có quy tắc cộng gộp hay không, và nếu có thì phạm vi nào hợp lệ.

Các tiêu chí gộp có thể gồm:

- Cùng yêu cầu mua/PR gốc.
- Cùng hợp đồng hoặc dự án.
- Cùng nhà cung cấp và nhóm hàng trong một khoảng thời gian.
- Cùng cost center/ngân sách.
- Cùng chương trình mua hoặc kế hoạch đã phê duyệt.

Không nên tự gộp mọi giao dịch cùng nhà cung cấp trong tháng nếu chính sách không yêu cầu; điều đó có thể gom nhầm các nhu cầu độc lập. Quy tắc cần xác định **grouping key, time window, loại chứng từ và ngoại lệ**.

Ví dụ, một PR 180 triệu được chia thành bốn PO 45 triệu. Nếu chính sách yêu cầu xét tổng giá trị nhu cầu/commitment, workflow phải phát hiện tổng 180 triệu và định tuyến theo ngưỡng tương ứng. Nếu các PO thuộc bốn hợp đồng độc lập, không được tự cộng gộp chỉ vì cùng nhà cung cấp.

### 12.1. Kiểm tra change order và cam kết lũy kế

Khi PO được tăng/giảm nhiều lần, lưu:

- Giá trị gốc được duyệt.
- Tổng giá trị các thay đổi đã duyệt.
- Giá trị hiện tại.
- Phần đã nhận/hạch toán.
- Phần cam kết còn lại.
- Người duyệt từng lần thay đổi và version policy.

Không được dùng số tiền đã nhận hoặc đã thanh toán thay cho tổng cam kết nếu ma trận yêu cầu xét toàn bộ giá trị hợp đồng.

## 13. Xử lý ngoại lệ và trạng thái workflow

Một workflow có thể có các trạng thái tham chiếu:

| Trạng thái | Ý nghĩa | Điều kiện chuyển |
| --- | --- | --- |
| DRAFT | Đang nhập, chưa gửi | Đủ dữ liệu và người tạo gửi |
| VALIDATION_FAILED | Thiếu/sai tiền tệ, UoM, phạm vi hoặc dữ liệu | Sửa dữ liệu và xác thực lại |
| PENDING_APPROVAL | Đang chờ một hoặc nhiều cấp | Người duyệt quyết định |
| RETURNED | Trả lại để sửa/bổ sung | Người tạo cập nhật và gửi lại |
| REJECTED | Bị từ chối | Đóng hoặc tạo yêu cầu mới theo chính sách |
| APPROVED | Đã đủ phê duyệt | Cho phép bước tiếp theo |
| CANCELLED | Đã hủy | Theo quyền và lý do |
| EXPIRED | Hết hiệu lực hoặc quá hạn theo quy tắc | Gia hạn hoặc gửi lại theo chính sách |

Đây là mô hình trạng thái minh họa, không phải tên trạng thái mặc định của mọi ERP.

### 13.1. Các trường hợp phải giữ/chặn

- Không xác định được pháp nhân hoặc cost center.
- Không có decision table hiệu lực.
- Tiền tệ không có tỷ giá được duyệt.
- Đơn vị tính không có hệ số quy đổi hợp lệ.
- Giá trị âm/0 trong loại chứng từ không cho phép.
- Không tìm thấy người duyệt hợp lệ.
- Có xung đột SoD.
- Giá trị thay đổi sau khi gửi duyệt nhưng chưa tính lại tuyến.
- Giao dịch thuộc loại cần phê duyệt đặc biệt nhưng thiếu dữ liệu phân loại.

Nguyên tắc an toàn là **fail closed**: không tự chuyển tới tuyến thấp nhất hoặc bỏ qua phê duyệt khi thiếu dữ liệu. Giữ chứng từ ở trạng thái có thể xử lý và hiển thị lý do cụ thể.

## 14. Kiểm thử decision table theo biên giá trị

### 14.1. Kiểm thử ngưỡng

Với ma trận mẫu 50 triệu và 200 triệu VND:

| Test ID | Giá trị chuẩn hóa | Tuyến kỳ vọng |
| --- | ---: | --- |
| VAL-01 | 49.999.999 | Trưởng bộ phận |
| VAL-02 | 50.000.000 | Trưởng bộ phận → Giám đốc chức năng |
| VAL-03 | 50.000.001 | Trưởng bộ phận → Giám đốc chức năng |
| VAL-04 | 199.999.999 | Trưởng bộ phận → Giám đốc chức năng |
| VAL-05 | 200.000.000 | Trưởng bộ phận → Giám đốc chức năng → CFO |
| VAL-06 | 200.000.001 | Trưởng bộ phận → Giám đốc chức năng → CFO |
| VAL-07 | Null/không có giá trị | Chặn xác thực |
| VAL-08 | Giá trị âm | Chặn hoặc chuyển workflow điều chỉnh riêng |

Các test ở ngay dưới, đúng và ngay trên ngưỡng là bắt buộc để phát hiện lỗi dùng nhầm `<` và `<=`.

### 14.2. Kiểm thử tiền tệ

| Test ID | Dữ liệu | Kết quả kỳ vọng |
| --- | --- | --- |
| CUR-01 | 2.000 USD × 25.000 VND/USD | 50 triệu VND; tuyến từ ngưỡng 50 triệu |
| CUR-02 | 1.999 USD × 25.000 | 49,975 triệu VND; tuyến dưới 50 triệu |
| CUR-03 | Thiếu tỷ giá tại ngày yêu cầu | Chặn gửi duyệt, không dùng tỷ giá 0 |
| CUR-04 | Có hai rate type khác nhau | Chọn đúng rate type được policy chỉ định |
| CUR-05 | Tỷ giá thay đổi sau khi gửi duyệt | Áp dụng snapshot/re-evaluation đúng quy tắc |
| CUR-06 | Kết quả quy đổi nằm sát ngưỡng | Làm tròn nhất quán theo precision và rounding policy |

### 14.3. Kiểm thử đơn vị tính và phạm vi đơn vị tổ chức

| Test ID | Dữ liệu | Kết quả kỳ vọng |
| --- | --- | --- |
| UOM-01 | 10 thùng × 12 chiếc/thùng × 1,2 triệu/thùng | Giá trị dòng 12 triệu; số lượng chuẩn 120 chiếc |
| UOM-02 | Mã UoM không có quy đổi | Chặn, yêu cầu Data Steward xử lý |
| UOM-03 | Quy đổi hết hiệu lực tại ngày chứng từ | Dùng phiên bản hợp lệ hoặc chặn theo chính sách |
| ORG-01 | TM01/CC-110 có ma trận riêng | Route theo đúng phạm vi TM01/CC-110 |
| ORG-02 | TM02/CC-220 có tuyến khác | Không lấy nhầm ma trận TM01 |
| ORG-03 | Thiếu cost center hoặc không có policy | Chặn, không dùng default thấp nhất |
| ORG-04 | CAPEX cần tuyến bổ sung | Kết hợp đủ phê duyệt nghiệp vụ và đầu tư |

## 15. Kiểm thử thứ tự duyệt, SoD và thay đổi chứng từ

| Test ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| FLOW-01 | PO 80 triệu | Trưởng bộ phận duyệt trước, sau đó Giám đốc chức năng |
| FLOW-02 | Cấp đầu từ chối | Không tạo task cấp tiếp theo; lưu lý do |
| FLOW-03 | Người tạo đồng thời là người duyệt | Chặn tự duyệt nếu SoD cấm; tìm người thay thế hợp lệ |
| FLOW-04 | Người duyệt vắng mặt, ủy quyền còn hiệu lực | Task chuyển đúng người được ủy quyền |
| FLOW-05 | Ủy quyền đã hết hạn | Không cho dùng quyền cũ |
| FLOW-06 | Thiếu role người duyệt | Giữ chờ và báo lỗi cấu hình |
| FLOW-07 | PO 45 triệu tăng thành 55 triệu khi đang chờ | Tính lại route và tạo lại task theo policy |
| FLOW-08 | PO 45 triệu đã duyệt, tăng thêm 10 triệu | Kích hoạt reapproval/change order theo quy tắc |
| FLOW-09 | Gửi duyệt lại sau khi trả về | Dùng giá trị và version policy đúng theo quy định |
| FLOW-10 | Người dùng đổi cost center sau khi đã route | Xác thực lại scope và tuyến duyệt |

Kiểm thử không chỉ xác nhận task xuất hiện. Cần xác nhận **ai nhìn thấy gì, ai có quyền thao tác, trạng thái trước/sau, lịch sử quyết định và giao dịch có được phép đi tiếp không**.

## 16. Từ decision table đến SIT/UAT và nghiệm thu

### 16.1. Phân biệt SIT và UAT

- **SIT:** xác nhận dữ liệu từ PR/PO, master data, tỷ giá, đơn vị tính và dịch vụ tổ chức được đưa vào rules engine đúng; kết quả route và thông điệp được ghi nhận chính xác.
- **UAT:** người dùng xác nhận tuyến phê duyệt phản ánh đúng quy chế, người duyệt đúng thẩm quyền, giao dịch trả lại/từ chối hoạt động đúng và chứng từ không thể vượt kiểm soát.
- **Regression:** bảo đảm các loại giao dịch và pháp nhân không bị ảnh hưởng bởi thay đổi ma trận.
- **Security/SoD test:** xác nhận không có tự duyệt, vượt phạm vi hoặc dùng quyền ủy quyền hết hạn.

### 16.2. Bằng chứng cần lưu

Mỗi test case nên ghi:

- Test ID, version workflow và version ma trận.
- Môi trường, pháp nhân, đơn vị và loại chứng từ.
- Giá trị gốc, tiền tệ, UoM, số lượng và đơn giá.
- Tỷ giá, ngày tỷ giá, rate type, kết quả quy đổi và rounding.
- Rule ID được chọn và tuyến duyệt kỳ vọng.
- Người duyệt thực tế, kết quả, thời gian và lý do.
- Trạng thái chứng từ trước/sau.
- Log lỗi hoặc bằng chứng xử lý ngoại lệ.
- Người thực hiện và người xác nhận.

Một ảnh chụp màn hình task phê duyệt không đủ chứng minh tính đúng đắn của tỷ giá hoặc giá trị. Phải có dữ liệu tính toán và rule ID để tái lập kết quả.

### 16.3. Tiêu chí nghiệm thu

Có thể xem workflow đạt khi:

1. Tất cả test biên giá trị và tiền tệ trọng yếu đạt.
2. Không có khoảng trống/chồng lấn trong decision table.
3. Quy đổi UoM và tiền tệ nhất quán với chính sách.
4. Đúng pháp nhân/đơn vị và phiên bản policy được áp dụng.
5. Người duyệt hợp lệ, đúng thứ tự và không vi phạm SoD.
6. Thay đổi chứng từ kích hoạt re-evaluation theo quy tắc.
7. Lỗi dữ liệu hoặc thiếu ma trận được chặn với thông báo có thể xử lý.
8. Có audit trail và bằng chứng để giải thích tại sao chứng từ đi vào tuyến đó.

## 17. Quản trị thay đổi ma trận sau go-live

Hạn mức có thể thay đổi khi doanh nghiệp tái cơ cấu, điều chỉnh ngân sách, mở pháp nhân mới hoặc thay đổi quy chế. Không nên sửa trực tiếp điều kiện workflow mà không versioning.

Mỗi lần thay đổi cần:

- Change ID và lý do.
- Ma trận cũ/mới, phạm vi pháp nhân và loại giao dịch.
- Ngày hiệu lực và quy tắc chuyển tiếp cho chứng từ đang chờ.
- Phân tích ảnh hưởng tới workflow, role, dữ liệu, báo cáo và test.
- Phê duyệt của Process Owner, Finance, Procurement và cấp có thẩm quyền.
- Test regression cho ngưỡng cũ/mới và giao dịch đang mở.
- Release manifest, lịch triển khai và phương án rollback/forward fix.

### 17.1. Chứng từ đang chờ khi chính sách đổi

Nếu một PO đang chờ duyệt theo ma trận version 1 và ma trận version 2 có hiệu lực từ ngày mai, cần quyết định:

- Giữ nguyên policy snapshot tại thời điểm gửi duyệt.
- Re-evaluate theo policy mới khi task tiếp theo được tạo.
- Hoặc yêu cầu gửi lại nếu thay đổi là trọng yếu.

Không để một cấp duyệt đã hoàn tất theo policy cũ bị xóa dấu vết. Lưu cả **policy version**, ngày hiệu lực và rule ID đã dùng.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| So sánh số tiền danh nghĩa giữa USD và VND | Route sai cấp duyệt | Chuẩn hóa về tiền tệ approval hoặc ma trận riêng theo currency |
| Không định nghĩa giá trị trước/sau thuế | Hai bên tính ngưỡng khác nhau | Chốt value basis trong policy |
| Dùng sai tỷ giá/ngày tỷ giá | Kết quả route không tái lập | Lưu rate type, source, date và snapshot |
| Làm tròn ở các bước khác nhau | Giao dịch sát ngưỡng route khác | Chuẩn hóa precision và rounding |
| Nhầm đơn vị thùng với chiếc | Tính sai số lượng hoặc giá trị | Lưu quantity UoM và price UoM, conversion factor |
| Không phân biệt cost center và UoM | Chọn nhầm ma trận hoặc sai giá trị | Trường dữ liệu riêng cho tổ chức và đo lường |
| Dùng một tuyến cho mọi pháp nhân | Sai thẩm quyền địa phương | Resolve scope trước khi route |
| Khoảng ngưỡng chồng lấn hoặc có gap | Nhiều tuyến hoặc không có tuyến | Decision table và boundary test |
| Thiếu default an toàn | Giao dịch thiếu dữ liệu đi vào tuyến thấp | Fail closed, giữ chờ và báo lỗi |
| Không xét tổng cam kết | Chia nhỏ giao dịch để tránh hạn mức | Grouping rule được phê duyệt |
| Không tính lại khi sửa PO | Giá trị mới vượt hạn mức nhưng giữ route cũ | Re-evaluation/change order |
| Người tạo tự duyệt | Vi phạm SoD | Kiểm tra actor/approver và delegation |
| Sửa ma trận không versioning | Không giải thích được quyết định cũ | Effective dating và policy snapshot |

## 19. Bộ hồ sơ bàn giao và checklist

### 19.1. Hồ sơ thiết kế

Một bộ hồ sơ nên gồm:

1. Ma trận phê duyệt nguồn đã được phê duyệt.
2. Định nghĩa value basis và thành phần tính toán.
3. Bảng tiền tệ chuẩn, tỷ giá, nguồn, ngày và quy tắc làm tròn.
4. Danh mục UoM và hệ số quy đổi có hiệu lực.
5. Danh sách pháp nhân, đơn vị tổ chức, cost center và phạm vi áp dụng.
6. Decision table với Rule ID, toán tử và kết quả.
7. Sơ đồ workflow, trạng thái, thứ tự và điều kiện hoàn tất.
8. Role/approver matrix, delegation và SoD.
9. Test case SIT/UAT, regression và bằng chứng.
10. Quy trình thay đổi policy, release và xử lý chứng từ đang chờ.

### 19.2. Checklist phê duyệt workflow

- [ ] Ma trận nguồn và người có thẩm quyền phê duyệt đã rõ.
- [ ] Loại chứng từ, phạm vi pháp nhân/đơn vị và ngày hiệu lực đã xác định.
- [ ] Giá trị dùng để so ngưỡng được định nghĩa (trước/sau thuế, chiết khấu, cước, tổng cam kết).
- [ ] Tiền tệ chuẩn, rate type, nguồn tỷ giá, ngày tỷ giá, precision và rounding đã chốt.
- [ ] Đơn vị tính số lượng, đơn vị tính giá và hệ số quy đổi được xác minh.
- [ ] Điều kiện theo loại hàng/rủi ro/đơn vị tổ chức được tách rõ khỏi điều kiện tiền tệ.
- [ ] Decision table không có gap hoặc overlap; có default behavior an toàn.
- [ ] Thứ tự duyệt, song song, delegation, escalation và SoD đã được mô tả.
- [ ] Thay đổi chứng từ sau gửi duyệt có quy tắc re-evaluation.
- [ ] Có chống chia nhỏ giao dịch nếu chính sách yêu cầu tổng cam kết.
- [ ] Có test dưới/đúng/trên ngưỡng, đa tiền tệ, UoM và nhiều pháp nhân.
- [ ] Có bằng chứng tính toán, rule ID, policy version và người duyệt.
- [ ] Có phương án xử lý giao dịch đang chờ khi ma trận thay đổi.
- [ ] Process Owner, Finance, Procurement, IT và QA đã ký xác nhận theo thẩm quyền.

## 20. Bài tập thực hành

### Đề bài

Một doanh nghiệp có ma trận phê duyệt PO bằng **VND** như sau:

- Dưới **50.000.000 VND**: Trưởng bộ phận duyệt.
- Từ **50.000.000 đến dưới 200.000.000 VND**: Trưởng bộ phận, sau đó Giám đốc chức năng.
- Từ **200.000.000 VND trở lên**: Trưởng bộ phận, Giám đốc chức năng, sau đó CFO.
- PO thuộc pháp nhân TM02 và cost center CC-220 cần thêm phê duyệt của Trưởng nhà máy trước khi hoàn tất tuyến chung.
- PO CAPEX cần thêm phê duyệt Finance theo quy chế đầu tư.
- Hệ thống dùng tỷ giá được Finance phê duyệt tại ngày gửi duyệt; kết quả quy đổi được làm tròn đến VND nguyên trước khi so ngưỡng.
- Hàng HH-08 có đơn vị tồn là chiếc; nhà cung cấp báo giá theo thùng, 1 thùng = 12 chiếc.
- PO có thể được sửa khi đang chờ duyệt; mọi thay đổi tổng giá trị phải đánh giá lại tuyến.
- Người tạo PO không được tự duyệt PO của mình.

Các PO thử:

| PO | Pháp nhân/đơn vị | Dữ liệu |
| --- | --- | --- |
| PO-01 | TM01/CC-110 | 49.999.999 VND |
| PO-02 | TM01/CC-110 | 50.000.000 VND |
| PO-03 | TM01/CC-110 | 2.000 USD; tỷ giá giả định 25.000 VND/USD |
| PO-04 | TM02/CC-220 | 10.000.000 VND, loại PO thường |
| PO-05 | TM01/CC-110 | CAPEX 220.000.000 VND |
| PO-06 | TM01/CC-110 | 10 thùng HH-08 × 1.200.000 VND/thùng |
| PO-07 | TM01/CC-110 | Ban đầu 45.000.000 VND, sửa thành 55.000.000 VND khi đang chờ duyệt |

**Yêu cầu:**

1. Xác định tuyến phê duyệt kỳ vọng cho từng PO, nêu rõ tuyến chung và tuyến bổ sung.
2. Tính giá trị chuẩn hóa cho PO-03 và PO-06; chỉ ra ngưỡng áp dụng.
3. Viết decision table rút gọn có điều kiện pháp nhân, cost center, loại giao dịch và giá trị.
4. Xác định cách workflow xử lý khi PO-07 thay đổi từ 45 triệu lên 55 triệu.
5. Nêu ít nhất sáu test case bổ sung cho điểm biên, thiếu tỷ giá, UoM không hợp lệ, SoD, delegation và ma trận không tìm thấy.
6. Nêu bằng chứng cần lưu để người kiểm toán giải thích vì sao từng PO được gửi tới các cấp duyệt tương ứng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**1. Tuyến:**
- PO-01: Trưởng bộ phận.
- PO-02: Trưởng bộ phận → Giám đốc chức năng.
- PO-03: 2.000 × 25.000 = **50.000.000 VND**, cùng tuyến PO-02.
- PO-04: tuyến chung theo giá trị dưới 50 triệu là Trưởng bộ phận, đồng thời có tuyến bổ sung Trưởng nhà máy theo TM02/CC-220. Thứ tự/kết hợp phải theo policy đã chốt.
- PO-05: tuyến giá trị từ 200 triệu: Trưởng bộ phận → Giám đốc chức năng → CFO, cộng phê duyệt Finance CAPEX theo quy chế. Cần xác định Finance CAPEX là bước riêng hay đã được đáp ứng bởi vai trò CFO; không tự bỏ một yêu cầu độc lập.
- PO-06: 10 thùng × 1,2 triệu/thùng = **12.000.000 VND**; quy đổi số lượng tồn = 120 chiếc. Tuyến giá trị dưới 50 triệu: Trưởng bộ phận. Không lấy 10 thùng × giá mỗi chiếc.
- PO-07: sau sửa, tổng 55 triệu; phải đánh giá lại và route theo tuyến 50–dưới 200 triệu. Hủy/đóng task cũ theo policy, lưu version và tạo task cần thiết.

**2. PO-03:** 50 triệu đúng ngưỡng, không thuộc nhóm dưới 50 triệu. PO-06 có giá trị 12 triệu; quy đổi UoM không làm thay đổi tổng tiền.

**3. Decision table:** lọc theo loại PO/CAPEX và pháp nhân/cost center trước; sau đó chọn khoảng giá trị; kết hợp tuyến bổ sung theo đơn vị và loại đầu tư. Rule phải không chồng lấn và không có default thấp khi thiếu scope.

**4. PO-07:** tính lại giá trị, ghi before/after, policy version, đóng/hủy task cũ, tạo route mới, thông báo người duyệt. Không giữ phê duyệt của tuyến cũ như thể giá trị chưa thay đổi.

**5. Test:** 49.999.999/50.000.000/199.999.999/200.000.000; thiếu tỷ giá; tỷ giá không đúng ngày; UoM không mapping; người tạo tự duyệt; delegation hết hạn; thiếu cost center; rule không hiệu lực; sửa PO khi chờ duyệt.

**6. Bằng chứng:** số tiền gốc, currency, UoM, quantity, conversion factor, rate/date/type, normalized amount, rounding, legal entity/cost center, transaction type, Rule ID, policy version, approver chain, quyết định và timestamp.

</details>

**Điểm cần ghi nhớ:** ma trận phê duyệt chỉ trở thành workflow đáng tin cậy khi mọi điều kiện được định nghĩa đủ rõ để máy tính đánh giá giống nhau trong mọi môi trường: **giá trị được tính theo cơ sở nào, tiền tệ được quy đổi bằng tỷ giá nào, đơn vị tính được chuẩn hóa ra sao, pháp nhân/đơn vị nào áp dụng và ai có thẩm quyền duyệt**. Decision table không có khoảng trống, kiểm thử điểm biên, lưu snapshot và kiểm soát thay đổi giúp quy trình phê duyệt ERP minh bạch, nhất quán và có thể kiểm toán.

