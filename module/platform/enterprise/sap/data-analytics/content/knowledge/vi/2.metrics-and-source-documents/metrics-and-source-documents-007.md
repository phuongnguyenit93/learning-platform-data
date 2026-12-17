# Chọn dấu số tiền cho doanh thu, hoàn trả và bù trừ

> Dấu của một số tiền chỉ có nghĩa khi đi cùng trường nguồn, đối tượng kế toán và chỉ tiêu đang tính. Hãy bảo toàn dấu gốc để đối chiếu, chuẩn hóa đúng một lần, rồi mới chọn cách trình bày doanh thu, khoản giảm trừ, tiền thu và công nợ; không lấy mọi giá trị tuyệt đối để làm báo cáo trông hợp lý.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt dấu của dữ liệu nguồn, dấu kế toán chuẩn hóa, dấu đóng góp vào chỉ tiêu và dấu hiển thị.
- Chọn quy tắc cho trường đã có dấu hoặc trường độ lớn đi kèm bên Nợ/Có mà không đảo dấu hai lần.
- Tính riêng doanh thu thuần, tiền thu và biến động phải thu từ cùng bộ chứng từ.
- Giải thích vì sao hoàn hàng, credit memo, hủy credit memo, hoàn tiền và bù trừ không dùng chung một hệ số dấu.
- Thiết kế bằng chứng nghiệm thu giữ được số âm hợp lệ, chứng từ đảo, quyền dữ liệu và các trường hợp chưa đủ thông tin.

## 1. Chốt “dương nghĩa là gì” trước khi viết công thức

Yêu cầu “doanh thu luôn dương” có thể chứa hai ý rất khác nhau: doanh thu phát sinh tăng được trình bày dương, hoặc mọi dòng âm đều bị đổi thành dương. Ý thứ nhất là một quy ước chỉ tiêu có thể hợp lý; ý thứ hai làm mất tác động của hoàn trả và điều chỉnh.

Một hóa đơn bán hàng có thể đồng thời tạo:

- Tăng phải thu khách hàng: dương nếu quy ước phải thu Nợ là dương.
- Ghi Có doanh thu: âm nếu quy ước số tiền kế toán Nợ dương/Có âm.
- Đóng góp tăng doanh thu thuần: dương trong báo cáo quản trị.
- Giá trị hiển thị dương ở một tài khoản thu nhập trong mô hình có xử lý dấu theo loại tài khoản.

Không có mâu thuẫn nếu bốn giá trị này được đặt tên và ánh xạ rõ. Sai sót xuất hiện khi cùng một trường bị gọi lần lượt là “amount”, “net” hoặc “doanh thu” mà không ghi quy ước.

| Đầu ra | Quy ước dương của bài học | Quy ước âm của bài học | Không được suy ra |
|---|---|---|---|
| Số tiền kế toán chuẩn hóa | Bên Nợ theo hợp đồng nguồn đã xác minh | Bên Có theo hợp đồng đó | Số âm luôn là nghiệp vụ xấu |
| Doanh thu thuần | Đóng góp làm tăng doanh thu | Giảm doanh thu hoặc điều chỉnh giảm hợp lệ | Thu tiền là tăng doanh thu |
| Tiền vào ngân hàng thuộc phạm vi | Tiền vào | Tiền ra/hoàn tiền | Mọi bù trừ đều có tiền vào |
| Biến động phải thu | Tăng số dư phải thu Nợ | Giảm phải thu hoặc tạo số dư Có | Số âm phải bị chặn về 0 |
| Giá trị giảm trừ trình bày theo độ lớn | Độ lớn khoản giảm được báo riêng | Không áp dụng nếu hợp đồng chỉ dùng độ lớn | Cộng độ lớn vào doanh thu thuần |

Đây là quy ước phục vụ phân tích trong bài, không phải yêu cầu thay đổi cách hạch toán SAP. Báo cáo kế toán và báo cáo quản trị có thể dùng cách trình bày khác; chúng phải nối được bằng một công thức công khai.

## 2. Bốn lớp dấu phải truy được về cùng một dòng

### 2.1. Dấu gốc của nguồn

Giữ nguyên số tiền và thuộc tính mà nguồn cung cấp: tên trường, đơn vị tiền tệ, loại tiền, bên Nợ/Có nếu có, chỉ báo negative posting và khóa dòng. Lưu cả tên đối tượng, edition/release, hợp đồng extraction và phiên bản mapping đã dùng.

Một cột hiển thị trên ứng dụng không nhất thiết là biểu diễn trường trích xuất. SAP mô tả các ứng dụng hiển thị Nợ/Có ở hai cột riêng và ứng dụng dùng một cột có dấu; negative posting cũng không thể được nhận diện chỉ từ việc thấy dấu trừ. Do đó, không chép quy tắc đọc màn hình thành công thức ETL nếu chưa kiểm tra nguồn cụ thể. [SAP: Display of Amounts and Negative Postings](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/75295ae1ef4a44d9972df8ebd0f64a44.html?locale=en-US&state=PRODUCTION).

### 2.2. Dấu kế toán chuẩn hóa

Bài sử dụng `fi_signed_amount`: số tiền theo quy ước Nợ dương/Có âm đã thống nhất, cho một loại tiền xác định. Đây là trường phân tích nội bộ, không khẳng định có một trường SAP tên như vậy.

Có hai hợp đồng thường gặp, không được tự trộn:

| Hợp đồng đã xác minh | Cách chuẩn hóa | Kiểm tra bắt buộc |
|---|---|---|
| `SIGNED_SOURCE`: nguồn đã xuất số có dấu theo đúng quy ước đích | Giữ nguyên giá trị nguồn | Dòng Nợ/Có chuẩn, đảo và negative posting của nguồn đều đối chiếu được |
| `MAGNITUDE_WITH_SIDE`: trường độ lớn không âm, có mã bên Nợ/Có, phạm vi chỉ gồm bút toán chuẩn | Nợ lấy độ lớn; Có lấy đối của độ lớn | Mapping mã bên và giả định không có negative posting được chứng minh |
| Định dạng hỗn hợp, không rõ dấu, không đủ thuộc tính | Không tự suy dấu | Đưa vào hàng đợi ngoại lệ, giữ dữ liệu gốc và người xử lý |

Với bút toán chuẩn của hợp đồng thứ hai:

```text
fi_signed_amount = magnitude          nếu side = DEBIT
fi_signed_amount = -magnitude         nếu side = CREDIT
```

`DEBIT`/`CREDIT` là nhãn đã chuẩn hóa trong ví dụ, không phải cam kết rằng mọi nguồn SAP dùng đúng hai chuỗi này. Không áp dụng công thức trên cho mọi negative posting. Nguồn, API và kiểu biểu diễn cụ thể phải được đối chiếu với tài liệu tương ứng cùng bút toán mẫu được kế toán xác nhận.

### 2.3. Dấu đóng góp vào chỉ tiêu

Sau chuẩn hóa mới chọn phạm vi tài khoản, trạng thái, loại dòng và ngày/kỳ của chỉ tiêu. Trong ví dụ đơn giản của bài:

```text
revenue_net = -SUM(fi_signed_amount của các dòng thuộc tập doanh thu đã chốt)
cash_in_net = SUM(fi_signed_amount của các dòng ngân hàng thuộc phạm vi)
ar_movement = SUM(fi_signed_amount của các dòng phải thu thuộc phạm vi)
```

Ba phép tính dùng ba tập dòng khác nhau. Không tính doanh thu bằng đối của tổng toàn chứng từ, vì chứng từ kế toán cân bằng có thể cho tổng bằng 0. Tập doanh thu thực tế phải chốt cách bao gồm doanh thu, giảm trừ và các tài khoản liên quan; không chỉ kiểm tra một tiền tố mã tài khoản phỏng đoán.

Nếu doanh nghiệp muốn một cột “hoàn trả” dương cho dễ đọc, có thể định nghĩa thêm `returns_magnitude` cho đúng loại điều chỉnh đã xác định. Doanh thu thuần vẫn sử dụng đóng góp có dấu. Không lấy toàn bộ các dòng giảm doanh thu rồi gọi tất cả là hoàn hàng; giảm giá, hủy hóa đơn và điều chỉnh sai khác là các nguyên nhân riêng.

### 2.4. Dấu hiển thị

Ví dụ mô hình nhiều measure có thể hiển thị trực tiếp `revenue_net = 80`. Mô hình tài khoản SAC có thể xử lý dấu theo loại tài khoản. Tài liệu SAC nêu cơ chế đổi dấu cho INC/LEQ, và lựa chọn khi nhập dữ liệu phải xét dấu ban đầu; không bật tùy chọn một cách máy móc. Cách xử lý còn phụ thuộc cấu hình mô hình, đường nhập và phiên bản. [SAP: About Dimensions and Measures](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/60ecbe219c894261bbf205892e3913d0.html?locale=en-US&state=PRODUCTION&version=release).

Biên bản đối chiếu nên ghi ba ảnh chụp kết quả: dữ liệu chuẩn hóa trước SAC, giá trị lưu/được truy vấn theo cấu hình model, và giá trị cuối trong story. Cột dương trên story không chứng minh tầng trước đã đúng.

Với mô hình chọn hiển thị trực tiếp measure quản trị, hai dòng kiểm chứng tối thiểu là `REV−100 → fi_signed_amount−100 → revenue_net+100` và `REV+20 → fi_signed_amount+20 → revenue_net−20`; net là 80. Với account model, lưu thêm giá trị thực tế trong model và account type trước khi so với kết quả hiển thị; không mặc định giá trị lưu của account model phải bằng measure quản trị. Cả hai đường phải giữ được lời giải thích cho từng dòng tăng và giảm, không chỉ cho tổng 80.

## 3. Hoàn trả, đảo và bù trừ không phải một nghiệp vụ

### 3.1. Hoàn hàng và credit memo

Một yêu cầu trả hàng là sự kiện quy trình; chưa tự chứng minh doanh thu kế toán đã giảm. Credit memo request cũng không đồng nghĩa với credit memo đã được ghi sổ. Cần chứng từ và trạng thái phù hợp hợp đồng báo cáo.

Trong ví dụ thuần túy không thuế, credit memo giảm giá trị bán 20 tạo Nợ doanh thu 20 và Có phải thu 20: đóng góp doanh thu là −20. Hủy chính credit memo đó có thể tạo tác động ngược lại, tăng doanh thu 20. Vì vậy, quy tắc “tên chứng từ chứa credit thì nhân −1” không đủ: phải phân biệt đối tượng, dòng kế toán và quan hệ hủy. SAP liệt kê invoice cancellation và credit memo cancellation là các tài liệu tham chiếu khác nhau. [SAP: Reference Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/df6fb6535fe6b74ce10000000a174cb4.html).

### 3.2. Hoàn tiền cho khách hàng

Hoàn tiền là biến động tiền. Giả sử khách có số dư Có 20 đã được chấp nhận hoàn: chi 20 làm giảm ngân hàng và tăng lại số dư bên Nợ của tài khoản khách hàng tương ứng; không nhất thiết phát sinh thêm doanh thu hay giảm doanh thu. Nếu đã có credit memo giảm doanh thu, ghi giảm doanh thu lần nữa lúc chi tiền sẽ đếm hai lần.

Không dùng ví dụ này làm công thức hạch toán chung. Cần xem các tài khoản, trạng thái và quy trình thực tế, đặc biệt khi hoàn khoản ứng trước hoặc hoàn giao dịch chưa từng tạo doanh thu.

### 3.3. Đảo kế toán và negative posting

Chứng từ đảo có danh tính và quan hệ với chứng từ gốc. Trong báo cáo phát sinh kế toán theo kỳ, thường phải giữ cả hai tác động ở đúng kỳ, không xóa gốc chỉ vì nó đã được đảo sau này. Trong một báo cáo trạng thái hiệu lực, có thể cần tập kết quả khác; phải ghi rõ đó không còn là cùng chỉ tiêu phát sinh.

Negative posting là đặc điểm hạch toán/biểu diễn riêng, không phải tên gọi cho mọi số âm. Tài liệu từng API có quy tắc giữa dấu số tiền và DebitCreditCode; không lấy quy tắc nhập API làm bằng chứng rằng cột CDS đã dùng cùng cách biểu diễn. [SAP: Journal Entry](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/92fed0579212c525e10000000a4450e5-28.html).

### 3.4. Bù trừ và nhận tiền

Bù trừ xác định các khoản được đối chiếu với nhau; nó không tự có nghĩa rằng tiền vừa về hoặc doanh thu vừa thay đổi. Một khoản thu đã ghi sổ có thể chưa bù trừ được nếu thiếu tham chiếu hoặc chưa khớp. Không đợi trạng thái cleared mới ghi nhận khoản thu trong báo cáo tiền vào đã định nghĩa theo bút toán ngân hàng. [SAP: Clearing of Open Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/64d8ff166ec447faa46061706c83f678.html).

Khi bù trừ thực tế có chiết khấu, phí, chênh lệch tỷ giá hoặc thuế, có thể phát sinh thêm dòng. Không bỏ các dòng này để ép phương trình tiền thu bằng giá trị hóa đơn. Quy tắc tài khoản và mức trọng yếu phải được chốt riêng. [SAP: Automatic Posting for Clearing Transactions](https://help.sap.com/docs/SAP_S4HANA_ONPREMISE/651d8af3ea974ad1a4d74449122c620e/cee9d353ca9f4408e10000000a174cb4.html).

## 4. Hợp đồng dấu có thể bàn giao

Một bảng mapping chỉ ghi `credit_memo = -1` không đủ. Hồ sơ phải chỉ ra ai đã chứng minh quy tắc bằng những dòng nào và khi nào cần dừng công bố.

| Trường hợp đồng | Giá trị mẫu của bài | Vì sao cần |
|---|---|---|
| Mã và phiên bản | `SIGN-REV-01 / v1` | Biết bản quy tắc đã tạo báo cáo |
| Đối tượng nguồn | Dòng hạch toán đã ghi sổ, mẫu giả định `JOURNAL_SAMPLE` | Không áp sang độ lớn Billing hoặc ảnh chụp UI |
| Grain/khóa | Hệ nguồn + công ty + năm tài chính + chứng từ + dòng + ngữ cảnh sổ nếu cần | Giữ danh tính khi nhận lại và khi trùng số |
| Số tiền nguồn | `source_signed_amount`, đã có dấu Nợ dương/Có âm | Không tái tính dấu bằng mã bên |
| Loại tiền | Số tiền tiền tệ công ty, VND | Không cộng transaction currency hỗn hợp |
| Phạm vi | Hai công ty A/B, tháng 11/2026, sáu chứng từ được kê dưới | Không dùng riêng số tổng để chứng minh |
| Dấu trung gian | `fi_signed_amount = source_signed_amount` | Chỉ một lần chuẩn hóa |
| Tập doanh thu | Chỉ những dòng nhóm REV được kế toán chấp nhận | Không lấy ngân hàng/AR làm doanh thu |
| Công thức | `revenue_net = -SUM(REV.fi_signed_amount)` | Giữ giảm trừ và tác động hủy |
| Ngoại lệ chặn | Thiếu loại tiền, mapping chưa rõ, khóa xung đột, trạng thái chưa xác nhận | Không tự gán 0 hoặc ABS |
| Xác nhận | Chủ chỉ tiêu duyệt ý nghĩa, kế toán nguồn duyệt dấu/bộ mẫu, đội dữ liệu giữ lineage | Có trách nhiệm cụ thể |

Tên `JOURNAL_SAMPLE`, REV, AR và BANK trong bài là tên học tập. Không tuyên bố chúng là CDS view, tài khoản hay API thật đã cài trong hệ thống.

Luồng áp dụng:

```mermaid
flowchart TD
    A["Đọc dòng và số tiền gốc"] --> B["Xác minh hợp đồng nguồn và loại tiền"]
    B --> C{"Đủ quy tắc dấu?"}
    C -->|Không| X["Giữ nguyên dòng và ghi ngoại lệ"]
    C -->|Có| D["Chuẩn hóa một lần và giữ thuộc tính gốc"]
    D --> E["Phân loại tập doanh thu, AR, ngân hàng"]
    E --> F["Tính đóng góp có dấu theo chỉ tiêu"]
    F --> G["Đối chiếu chứng từ và từng công ty"]
    G --> H["Kiểm tra quy tắc dấu của model và story"]
    H --> I["Chấp nhận có bằng chứng hoặc chặn công bố"]
```

## 5. Sản phẩm mẫu: cùng chứng từ nhưng ba chỉ tiêu khác nhau

### 5.1. Dữ kiện và giả định

Hai công ty giả định A và B, cùng VND, không có số dư đầu kỳ. Tất cả sáu chứng từ đã ghi sổ trong tháng 11/2026 và thuộc một sổ kế toán đã chốt. Ví dụ bỏ qua thuế, phí, chiết khấu và ngoại tệ để cô lập vấn đề dấu. `D`/`C` trong bảng là nhãn Nợ/Có đã chuẩn hóa cho bút toán chuẩn; nguồn của case đã cung cấp `fi_signed_amount` đúng.

- A xuất hóa đơn 100, chấp nhận credit memo giảm doanh thu 20, nhận tiền 60.
- B xuất hóa đơn 80, chấp nhận credit memo giảm doanh thu 10, nhận tiền 50.
- Số tiền trong mọi bảng của case là **triệu VND**; số `100` không phải `100 VND`.
- Dòng REV của credit memo là khoản giảm doanh thu đã ghi sổ, không phải một khoản chi ngân hàng. Không có chứng từ hoàn tiền trong tập này.

| Công ty | Chứng từ/dòng | Nhóm dòng | Bên | `fi_signed_amount` | Đóng góp doanh thu | Đóng góp tiền vào | Đóng góp AR |
|---|---|---|---|---:|---:|---:|---:|
| A | A-INV/1 | AR | D | +100 | 0 | 0 | +100 |
| A | A-INV/2 | REV | C | −100 | +100 | 0 | 0 |
| A | A-CM/1 | REV | D | +20 | −20 | 0 | 0 |
| A | A-CM/2 | AR | C | −20 | 0 | 0 | −20 |
| A | A-PAY/1 | BANK | D | +60 | 0 | +60 | 0 |
| A | A-PAY/2 | AR | C | −60 | 0 | 0 | −60 |
| B | B-INV/1 | AR | D | +80 | 0 | 0 | +80 |
| B | B-INV/2 | REV | C | −80 | +80 | 0 | 0 |
| B | B-CM/1 | REV | D | +10 | −10 | 0 | 0 |
| B | B-CM/2 | AR | C | −10 | 0 | 0 | −10 |
| B | B-PAY/1 | BANK | D | +50 | 0 | +50 | 0 |
| B | B-PAY/2 | AR | C | −50 | 0 | 0 | −50 |

Các nhãn chứng từ là định danh rút gọn để học; bộ kiểm thử thật phải thay bằng khóa đầy đủ của nguồn.

### 5.2. Tính độc lập trước khi xem dashboard

```text
A: doanh thu = 100 - 20 = 80
   tiền vào = 60
   biến động AR = 100 - 20 - 60 = 20

B: doanh thu = 80 - 10 = 70
   tiền vào = 50
   biến động AR = 80 - 10 - 50 = 20

Toàn phạm vi: doanh thu = 150; tiền vào = 110; AR = 40
Kiểm tra nhóm tài khoản: REV -150 + BANK 110 + AR 40 = 0
```

Vì không có số dư đầu kỳ và không có phát sinh khác, AR cuối kỳ bằng 40 trong riêng case này. Nếu có số dư đầu kỳ, phải cộng số dư đầu kỳ và đủ biến động; không gọi mọi tổng phát sinh AR là số dư cuối kỳ.

| Đầu ra phải bàn giao | A | B | A+B | Đơn vị và kiểm tra |
|---|---:|---:|---:|---|
| Doanh thu tăng gộp của hóa đơn | 100 | 80 | 180 | Không trừ cash receipt |
| Giảm trừ credit memo theo độ lớn | 20 | 10 | 30 | Báo riêng để giải thích net |
| Doanh thu thuần | 80 | 70 | 150 | 180 − 30; từ bốn dòng REV |
| Tiền vào | 60 | 50 | 110 | Từ hai dòng BANK |
| Biến động phải thu | 20 | 20 | 40 | Từ sáu dòng AR |
| Tổng signed của cả nhật ký | 0 | 0 | 0 | Cả 12 dòng, không phải doanh thu |

Tổng `ABS` của bốn dòng REV là 210, không phải 150. Tổng độ lớn của cả 12 dòng là 640, không phải doanh thu hay tiền thu. Hai con số này cho thấy “bỏ dấu âm rồi cộng” có thể tạo kết quả rất lớn nhưng vô nghĩa.

### 5.3. Ba quyết định thiết kế

1. **Giữ một dấu kế toán chuẩn hóa, tạo nhiều measure riêng.** Nhờ đó một dòng có thể tham gia kiểm tra nhật ký mà không bị đổi dấu gốc theo yêu cầu của từng biểu đồ. Revenue âm/dương là phép chiếu có giải thích, không phải ghi đè amount nguồn.
2. **Đối chiếu theo nhóm tài khoản lẫn công ty.** Tổng 150 có thể vô tình đúng trong khi A bị giảm 10 và B bị tăng 10. Tài khoản được phép nhìn A phải nhận 80, không nhận tổng 150 hoặc một tổng đã cộng B rồi mới che nhãn.
3. **Tách lý do nghiệp vụ khỏi dấu.** Credit memo, hủy credit memo và nhận tiền có quan hệ riêng. Hệ số dấu dựa vào dữ liệu chuẩn hóa và chỉ tiêu; loại chứng từ giúp phân loại, truy vết và kiểm tra ngoại lệ, không thay thế hoàn toàn quy tắc nguồn.

### 5.4. Nhánh biên: hủy credit memo ở tháng sau

Ngày 03/12/2026, A hủy credit memo 20 của tháng 11 bằng một chứng từ kế toán chuẩn trong giả định này: AR +20 và REV −20. Đây là case phát sinh thêm, **không cộng vào bảng tháng 11 ở trên**.

- Báo cáo phát sinh theo kỳ tháng 11 giữ doanh thu A=80, B=70.
- Tháng 12 có đóng góp doanh thu +20 và AR +20 từ chứng từ hủy; không có tiền vào mới.
- Báo cáo trạng thái hiệu lực đến 03/12 có thể mô tả A không còn khoản giảm 20 đó, nhưng phải ghi rõ phạm vi và công thức khác với phát sinh tháng 11.
- Không xóa A-CM khỏi bản công bố tháng 11 hoặc biến chứng từ hủy thành một lần hoàn tiền.

Nếu hệ thống sử dụng negative posting, bổ sung bộ mẫu được xác nhận theo chính nguồn đó. Không suy từ tên “hủy” rằng mỗi trường tiền phải nhân −1 một lần nữa.

### 5.5. Biên bản nghiệm thu mẫu

| Ca thử | Dữ kiện/điều kiện | Kỳ vọng | Bằng chứng cần lưu |
|---|---|---|---|
| SG-01 | 12 dòng nguồn đã chuẩn hóa | 12 khóa duy nhất, từng chứng từ cân bằng | Mẫu nguồn và bảng mapping từng dòng |
| SG-02 | Nhóm REV tháng 11 | A=80, B=70, tổng 150 | Danh sách bốn dòng REV cùng công thức |
| SG-03 | Nhóm BANK/AR | BANK 110, AR 40, không lấy tiền thu làm doanh thu | Đối chiếu hai measure với dòng gốc |
| SG-04 | Nhận lại nguyên 12 dòng với cùng phiên bản | Vẫn 12 khóa; 150/110/40 không đổi | Log nạp và kết quả trước/sau |
| SG-05 | `U-A` chỉ có quyền A | Doanh thu 80, tiền 60, AR 20; không lộ B/tổng 150 | Query và story theo chính U-A |
| SG-06 | `U-0` không có quyền A/B | Không có chi tiết hay aggregate của A/B | Thử âm tính ở đường truy cập được cấp |
| SG-07 | Model/story đổi cấu hình dấu | Hóa đơn A góp +100, credit memo A góp −20, A net 80; A+B net 150. Trace tách giá trị nguồn, canonical, giá trị model và kết quả hiển thị | Metadata trước/sau thay đổi và kết quả từng dòng mẫu |
| SG-08 | Dòng có loại tiền hoặc nghĩa dấu chưa xác nhận | Giữ ngoại lệ, chặn kết luận “đã đối soát đủ” | Danh sách lỗi, ảnh hưởng và người xử lý |

Đây là kết quả kỳ vọng cho dữ liệu giả lập, không phải báo cáo rằng đã chạy thử trên một tenant SAP thật. Khi đưa vào hệ thống, chốt ngưỡng làm tròn cho từng loại tiền và lưu truy vấn/phiên bản đã thực thi.

## 6. Triển khai phép tính mà không che mất bằng chứng

Đoạn SQL dưới đây minh họa một **bảng đã chuẩn hóa và được kiểm tra phạm vi**, không phải câu lệnh chạy trực tiếp trên SAP. `account_group` đã được mapping 1-1 theo dòng và ngày hiệu lực; `fi_signed_amount` đã có dấu. Không thêm `ABS` hoặc nhân lại theo debit/credit trong truy vấn này.

```sql
SELECT company_code,
       currency_code,
       -SUM(CASE WHEN account_group = 'REV'
                 THEN fi_signed_amount ELSE 0 END) AS revenue_net,
        SUM(CASE WHEN account_group = 'BANK'
                 THEN fi_signed_amount ELSE 0 END) AS cash_in_net,
        SUM(CASE WHEN account_group = 'AR'
                 THEN fi_signed_amount ELSE 0 END) AS ar_movement
FROM accepted_journal_sample
WHERE posting_period = '2026-11'
  AND scope_id = 'SIGN-REV-01'
GROUP BY company_code, currency_code;
```

Các điều kiện tồn tại trước truy vấn: khóa không bị nhân bởi join, trạng thái ghi sổ hợp lệ, loại tiền không rỗng, mapping không thiếu, không có bản giao trùng đang được cộng thêm, và quyền đã thực thi ở lớp phù hợp. `ELSE 0` chỉ cho dòng thuộc nhóm khác đã biết; không dùng nó để biến tài khoản chưa mapping thành không ảnh hưởng.

Đối với tổng cân bằng nhật ký, cần cả chứng từ và đầy đủ dòng thuộc cùng sổ/loại tiền. Dữ liệu chỉ gồm dòng doanh thu không cần có tổng 0. Ngược lại, tổng 0 cũng chưa chứng minh chỉ tiêu đúng: có thể vừa bỏ dòng Nợ vừa bỏ dòng Có của một chứng từ.

Với dữ liệu đa tiền tệ, đối chiếu từng currency type trước. Không cộng 100 USD và 80 triệu VND rồi áp một dấu chung. Nếu chuyển đổi để báo cáo hợp nhất, tỷ giá và thứ tự làm tròn là một phần hợp đồng; chênh lệch tỷ giá không phải sai dấu để sửa bằng `ABS`.

Trong SAC, lưu một bộ kiểm thử nhỏ có cả hóa đơn, credit memo và hủy credit memo. Kiểm tra lại khi thay model type, import option, account type, công thức hoặc quy tắc hiển thị. Tài liệu nhập Account Model ghi rõ lựa chọn đảo dấu liên quan đến loại tài khoản và cấu hình; không coi một screenshot cấu hình ở tenant khác là giá trị mặc định của tenant đang dùng. [SAP: Import and Prepare Fact Data in an Account Model](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/cf82b68af0644fe799fb4eb413bd9ffe.html).

## 7. Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Hệ quả hoặc nguyên nhân | Cách sửa cụ thể |
|---|---|---|
| Dùng `ABS(amount)` cho tất cả doanh thu | Case có REV−100 và REV+20 thành 120 thay vì net 80 | Bảo toàn signed amount, định nghĩa revenue = đối tổng đúng tập REV |
| Trường nguồn đã có dấu vẫn nhân lại theo bên Có | Dòng REV−100 bị đổi thành +100 trước khi áp công thức, rồi net sai | Ghi `SIGNED_SOURCE` trong hợp đồng và có ca thử từng dòng |
| Cứ credit memo là −1, hủy credit memo cũng −1 | Bỏ sót việc hủy giảm trừ làm tăng trở lại doanh thu | Dùng quan hệ chứng từ và tác động đã ghi sổ, có mẫu hủy credit memo |
| Trừ mọi khoản thu khỏi doanh thu | Lẫn chỉ tiêu phát sinh bán hàng với dòng tiền | Tách REV, BANK và AR thành ba measure như case |
| Dòng cleared bị xóa khỏi báo cáo doanh thu | Doanh thu thay đổi theo thanh toán dù kỳ/chứng từ bán không đổi | Bộ lọc doanh thu theo hợp đồng ghi nhận; trạng thái công nợ ở measure khác |
| Lấy dấu trừ làm bằng chứng negative posting | Trộn biểu diễn UI, API và trường trích xuất | Giữ chỉ báo và thuộc tính nguồn; thử bút toán được xác nhận theo đúng edition/API |
| Story dương nên cho rằng pipeline đã đúng | Hai lần đảo dấu có thể che nhau; tổng con/công thức khác lại sai | Đối chiếu amount gốc → canonical → measure → story và metadata cấu hình |
| Đưa ngoại lệ thiếu mapping về 0 | Tổng nhìn gọn nhưng thiếu dữ liệu, khó phát hiện | Báo số dòng/giá trị chưa xác nhận, chặn nghiệm thu đầy đủ |

## 8. Bài thực hành

### Bài 1. Hai hợp đồng nguồn

Nguồn X xuất hai dòng REV đã có dấu: `−120` cho hóa đơn và `+15` cho credit memo. Nguồn Y xuất hai dòng tương ứng với `magnitude=120, side=CREDIT` và `magnitude=15, side=DEBIT`; xác nhận đây là bút toán chuẩn, không có negative posting. Tất cả cùng triệu VND.

Lập bảng source amount, chế độ, `fi_signed_amount` và đóng góp doanh thu cho bốn bản ghi. Hai nguồn mô tả cùng nghiệp vụ để so sánh, **không cộng hai nguồn với nhau**. Tính doanh thu của từng nguồn và nêu một ca thử bắt lỗi đảo dấu hai lần.

### Bài 2. Doanh thu hay tiền thu?

Công ty C xuất hóa đơn 90: AR+90, REV−90; credit memo 10: REV+10, AR−10; nhận tiền 30: BANK+30, AR−30. Không số dư đầu kỳ, thuế hay phát sinh khác; cùng loại tiền và kỳ. Tính doanh thu thuần, tiền vào, AR và tổng nhật ký. Người viết story đề nghị doanh thu là `90−10−30=50`; hãy chỉ rõ chỉ tiêu nào thực sự bằng 50.

### Bài 3. Khoản chi hoàn tiền

Một khách có số dư Có AR 20 từ khoản nộp thừa đã ghi sổ từ kỳ trước. Trong kỳ này chỉ có chứng từ chi hoàn: AR+20, BANK−20, không có dòng REV. Không có phát sinh khác. Trình bày tiền vào ròng kỳ này, biến động AR, số dư AR sau chi, doanh thu kỳ này của tập đã cho; phân biệt số dư với biến động. Nêu bằng chứng cần có để không trừ doanh thu một lần nữa.

### Bài 4. Chốt nghiệm thu khi có negative posting chưa xác minh

Bản chốt dự kiến có hai nhóm: nhóm chuẩn đã đối chiếu cho doanh thu A 80/B 70; nhóm N có hai dòng gắn cờ negative posting, trị số nguồn `+25` và `−25`, nhưng chưa rõ field là dấu đã chuẩn hóa hay biểu diễn API. Model SAC là account model có INC; đội tích hợp vừa đổi lựa chọn nhập dấu.

Lập bảng tối thiểu bốn ca thử về dấu nguồn, cấu hình model, quyền `U-A`/`U-0` và nhận lại dữ liệu. Nêu trường hợp nào có thể xác nhận cục bộ, trường hợp nào chặn công bố đầy đủ. Không tự cộng nhóm N vào doanh thu chỉ vì tổng hai trị số bằng 0.

## 9. Câu hỏi tự kiểm tra

1. Vì sao cùng hóa đơn có thể mang số tiền doanh thu Có âm ở tầng kế toán nhưng dương trên báo cáo quản trị?
2. Khi nào công thức độ lớn nhân dấu theo Nợ/Có được dùng, và vì sao không mở rộng mù sang negative posting?
3. Khoản thu được ghi sổ nhưng chưa bù trừ có bị loại khỏi tiền vào không?
4. Tại sao một tổng nhật ký bằng 0 không đủ để chấp nhận doanh thu?
5. Hủy credit memo có luôn là một khoản tiền ra không? Cần nhìn thêm những dòng và quan hệ nào?

## 10. Đáp án gợi ý

<details>
<summary>Đối chiếu bài thực hành</summary>

**Bài 1.**

| Nguồn/dòng | Chế độ | Dữ kiện nguồn | `fi_signed_amount` | Đóng góp doanh thu |
|---|---|---|---:|---:|
| X/hóa đơn | SIGNED_SOURCE | −120 | −120 | +120 |
| X/credit memo | SIGNED_SOURCE | +15 | +15 | −15 |
| Y/hóa đơn | MAGNITUDE_WITH_SIDE | 120, CREDIT | −120 | +120 |
| Y/credit memo | MAGNITUDE_WITH_SIDE | 15, DEBIT | +15 | −15 |

Mỗi nguồn cho 105; không cộng thành 210. Ca thử X/hóa đơn phải giữ canonical−120; nếu phần chuẩn hóa biến nó thành +120 do áp thêm bên Có thì FAIL trước cả khi vào story. So cặp chi tiết lẫn net để tránh hai lỗi triệt tiêu tình cờ.

**Bài 2.** Doanh thu=90−10=80, tiền vào=30, AR=90−10−30=50. Tổng nhóm REV−80 + BANK30 + AR50=0. Giá trị 50 là số dư AR cuối kỳ trong điều kiện số dư đầu kỳ bằng 0 và đầy đủ phát sinh đã cho, không phải doanh thu. Việc khách chưa trả hết không tự hủy phần doanh thu đã ghi nhận.

**Bài 3.** Tiền vào ròng=−20 (chi ra 20); biến động AR=+20; số dư AR ban đầu −20 cộng biến động +20 thành 0. Doanh thu từ tập phát sinh kỳ này là 0 vì không có dòng REV, không có nghĩa toàn doanh nghiệp không có doanh thu ngoài tập. Cần chứng từ khoản nộp thừa, chứng từ hoàn và quan hệ tài khoản khách hàng, trạng thái đã ghi sổ, kỳ/loại tiền và bằng chứng không kèm credit memo giảm doanh thu mới. Không dùng biến động AR +20 làm doanh thu +20.

**Bài 4.**

| Ca thử | Bằng chứng/điều kiện cần | Kết quả quyết định |
|---|---|---|
| N-01: nghĩa dấu nhóm N | Tài liệu đúng field/API, chỉ báo, mẫu bút toán nguồn và xác nhận kế toán | Chưa có bằng chứng thì giữ ngoại lệ, chưa xác nhận doanh thu đầy đủ |
| N-02: thay import/model | Dùng hai dòng A: REV−100 của hóa đơn và REV+20 của credit memo; canonical giữ nguyên, đóng góp quản trị lần lượt +100/−20. Lưu account type, lựa chọn nhập, giá trị model và giá trị hiển thị trước/sau đổi cấu hình | Xác nhận cục bộ phần chuẩn khi từng tác động đúng, A net 80/B net 70; không lấy net đúng thay kiểm tra từng dòng và không suy cho nhóm N |
| N-03: quyền | U-A chỉ thấy phần A 80; U-0 không thấy chi tiết/aggregate; nhóm N chưa được công bố | Không dùng tài khoản admin làm bằng chứng thay U-A/U-0 |
| N-04: nhận lại | Giữ nguyên khóa và phiên bản dữ liệu chuẩn, không cộng chồng bản giao; theo dõi riêng N | Phần chuẩn không tăng gấp đôi; nhóm N chưa xác minh vẫn chặn chốt đầy đủ |

Không đoán đóng góp REV từ hai trị số N có tổng 0: có thể chúng khác nhóm tài khoản, loại tiền hoặc phép biểu diễn, và tổng 0 không chứng minh mỗi dòng được hiểu đúng. Báo tiến độ “phần chuẩn đã đối chiếu, nhóm N chưa đủ bằng chứng”, không gắn nhãn toàn báo cáo PASS.

</details>

<details>
<summary>Đối chiếu câu hỏi tự kiểm tra</summary>

1. Hai lớp có quy ước khác: dòng Có doanh thu ở canonical Nợ dương/Có âm là âm; measure quản trị lấy đối tổng tập doanh thu nên tăng doanh thu là dương. Phải ghi rõ phép ánh xạ thay vì ghi đè nguồn.
2. Dùng khi hợp đồng nguồn xác nhận một độ lớn không âm, mã bên đúng và mẫu nằm trong phạm vi bút toán chuẩn. Negative posting có quy tắc riêng giữa dấu và thuộc tính; suy từ một dấu trừ hoặc mã bên đơn lẻ có thể đảo sai tác động.
3. Không bị loại chỉ vì chưa cleared nếu chỉ tiêu tiền vào được định nghĩa theo bút toán ngân hàng đã ghi sổ và phạm vi phù hợp. Trạng thái bù trừ cho biết quan hệ công nợ, không thay thế bằng chứng dòng tiền.
4. Có thể thiếu cả hai phía của một chứng từ, lấy sai tập doanh thu hoặc sai phân bổ công ty mà nhật ký còn cân bằng. Cần số khóa, từng chứng từ, REV/BANK/AR và tổng con theo quyền.
5. Không. Hủy credit memo có thể đảo tác động giảm doanh thu và công nợ; phải xem quan hệ gốc–hủy, kỳ và dòng đã ghi sổ. Chỉ có dòng ngân hàng thuộc khoản chi mới chứng minh tiền ra trong hợp đồng dòng tiền.

</details>

## 11. Checklist nghiệm thu hợp đồng dấu

- [ ] Đã định nghĩa ý nghĩa dương/âm cho từng measure, không dùng một “amount” chung cho mọi mục đích.
- [ ] Giữ được số tiền gốc, field nguồn, currency type, mã tiền, khóa và thuộc tính dấu cần thiết.
- [ ] Chốt rõ nguồn đã có dấu hay nguồn độ lớn/bên Nợ Có; chuẩn hóa đúng một lần.
- [ ] Có mẫu hóa đơn, giảm trừ, hủy credit memo và negative posting nếu nguồn có hỗ trợ/phát sinh.
- [ ] Tập tài khoản và trạng thái của doanh thu khác với tập ngân hàng/phải thu, có mapping đầy đủ.
- [ ] Không lấy ABS hoặc thay dòng chưa hiểu bằng 0 để làm tổng khớp.
- [ ] Đối chiếu từng dòng/chứng từ, từng công ty và từng loại tiền; không chỉ nhìn tổng toàn cục.
- [ ] Kiểm tra nhận lại dữ liệu không tạo thêm đóng góp tiền cho cùng một dòng đã chấp nhận.
- [ ] Quy tắc hiển thị/import/account type của SAC có phiên bản và bằng chứng trước/sau thay đổi.
- [ ] U-A và U-0 được kiểm thử ở cả chi tiết lẫn aggregate; không lộ tổng ngoài phạm vi.
- [ ] Tách phát sinh theo kỳ khỏi số dư và khỏi trạng thái hiệu lực; chứng từ khác kỳ không bị xóa tùy ý.
- [ ] Danh sách ngoại lệ có ảnh hưởng, người xác nhận và điều kiện mở chốt công bố rõ ràng.

## 12. Ghi nhớ

Hãy trả lời được bốn câu hỏi cho một ô số: nguồn đã biểu diễn tiền thế nào, tầng dữ liệu chuẩn hóa ra sao, dòng nào đóng góp vào chỉ tiêu, và model/story đã đổi cách nhìn dấu ở đâu. Doanh thu 150, tiền 110 và AR 40 trong case cùng đúng; thay chúng bằng một tổng dương duy nhất sẽ làm mất ý nghĩa nghiệp vụ.

## 13. Tài liệu tham khảo

Các nguồn sau là tài liệu chính thức để kiểm tra những điểm sản phẩm đã dùng trong bài. Chọn đúng edition, release và đường kết nối của hệ thống thực tế; ví dụ giả lập không xác nhận tenant nào đã cấu hình đúng các lựa chọn đó.

1. [SAP S/4HANA Cloud — Display of Amounts and Negative Postings](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/75295ae1ef4a44d9972df8ebd0f64a44.html?locale=en-US&state=PRODUCTION): phân biệt biểu diễn một cột/hai cột và dấu hiệu negative posting.
2. [SAP S/4HANA Cloud — Journal Entry](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/92fed0579212c525e10000000a4450e5-28.html): tra ngữ nghĩa số tiền và DebitCreditCode trong ngữ cảnh dịch vụ, không dùng thay đặc tả CDS.
3. [SAP S/4HANA Cloud — Reference Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/df6fb6535fe6b74ce10000000a174cb4.html): quan hệ hóa đơn, credit memo và các loại chứng từ hủy.
4. [SAP S/4HANA Cloud — Clearing of Open Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/64d8ff166ec447faa46061706c83f678.html): bối cảnh đối chiếu khoản mở và nguyên nhân khoản thu chưa bù trừ được.
5. [SAP S/4HANA — Automatic Posting for Clearing Transactions](https://help.sap.com/docs/SAP_S4HANA_ONPREMISE/651d8af3ea974ad1a4d74449122c620e/cee9d353ca9f4408e10000000a174cb4.html): các dòng bổ sung có thể phát sinh khi clearing, như chiết khấu hoặc chênh lệch tỷ giá.
6. [SAP Analytics Cloud — About Dimensions and Measures](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/60ecbe219c894261bbf205892e3913d0.html?locale=en-US&state=PRODUCTION&version=release): cơ chế account type và cách dấu được xử lý khi phân tích.
7. [SAP Analytics Cloud — Import and Prepare Fact Data in an Account Model](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/cf82b68af0644fe799fb4eb413bd9ffe.html): kiểm tra tùy chọn nhập theo account type ở đúng cấu hình model/data center.
