# Phân tích hóa đơn mua bị chặn do chênh lệch giá hoặc số lượng

## 1. Mục tiêu và phạm vi bài thực hành

Một hóa đơn mua bị chặn không nhất thiết là hóa đơn chưa được ghi sổ. Người phân tích phải xác định được chứng từ đang ở đâu, phần nào sai và khóa nào còn hiệu lực trước khi đề nghị xử lý.

Bài thực hành thuộc phạm vi SAP Functional, nối kiểm tra hóa đơn trong MM với công nợ và thanh toán trong FI. Kết quả cần tạo là một hồ sơ phân tích có thể truy ngược về đơn mua, phiếu nhận hàng, hóa đơn và quyết định xử lý, không phải chỉ một ảnh màn hình hết thông báo lỗi.

Sau bài này, người học cần làm được:

- Phân biệt sai số lượng với sai đơn giá, kể cả khi tổng tiền chênh giống nhau.
- Xác định lượng còn được lập hóa đơn tại đúng thời điểm và đúng phạm vi đối chiếu.
- Tách bản nháp bị giữ, hóa đơn đã hạch toán nhưng bị chặn thanh toán, khóa thanh toán cấp đối tác và khóa mua mới.
- Đề xuất sửa lỗi mà không tạo thêm lượng nhận hàng, công nợ hoặc lần thanh toán.
- Kiểm chứng người có quyền xử lý, lý do gỡ khóa và bằng chứng chống hóa đơn trùng.

**Giới hạn:** đây là bài học với dữ liệu giả lập TM-08, không phải hướng dẫn xử lý thuế thực tế hoặc một xác nhận đã chạy SAP. Chỉ thực hành trên bản sao thử nghiệm được phép sử dụng. Không dùng tài khoản ngân hàng thật, không gửi tệp cho ngân hàng và không thay cấu hình hệ thống vận hành.

## 2. Dữ kiện thực hành TM-08

### 2.1. Phạm vi tổ chức và tiền tệ

Công ty TM01, kho K01, tổ chức mua M01, tháng 06/2026, giờ Việt Nam. Hàng HH-08 tính theo chiếc; đơn giá mua ban đầu là 100.000 đồng/chiếc. Thuế, chiết khấu và chênh lệch tỷ giá trong ca chính đều bằng 0.

NCC-08 là nhà cung cấp của đơn PO-08. Tồn đầu và phải trả đầu ca chính bằng 0. Không tự bổ sung giao dịch ngoài những giao dịch nêu trong bài.

| Mốc | Chứng từ hoặc sự kiện | Dữ kiện để phân tích |
|---|---|---|
| 01/06 | PR-08 | Yêu cầu mua 100 chiếc đã được duyệt. |
| 02/06 | PO-08 | Đặt 100 chiếc, tổng tiền hàng 10.000.000 đồng. |
| 04/06 | GR-81 | Nhận 60 chiếc đạt yêu cầu. |
| 04/06 | IV-81 đúng | Chấp nhận hóa đơn 60 chiếc, 6.000.000 đồng, chưa thanh toán. |
| Nhánh thử IV-81 | Bản nháp sai | Người nhập đề nghị 61 chiếc ở đúng đơn giá 100.000 đồng; dung sai số lượng của phép thử bằng 0. |
| 05/06 | HOLD-08 | Đình chỉ mua mới do đề nghị đổi tài khoản; đơn cũ vẫn còn 40 chiếc mở. |
| 07/06 | GR-82 và IV-82 | Sau phê duyệt tiếp tục đơn cũ, nhận 40 chiếc; hóa đơn 4.000.000 đồng. |
| 16/06 | Xác minh đối tác | Bác đề nghị đổi ngân hàng; tiếp tục dùng tài khoản cũ đã xác minh. |
| 18/06 | PAY-08, dòng P1 | Mô phỏng thanh toán IV-81 và IV-82 tổng 10.000.000 đồng. |

**Quy tắc của nhánh IV-81:** giữ bản nháp 61 chiếc để xử lý sai lệch, không ghi bản sai vào ca chính; chỉ ghi bản đúng 60 chiếc. Chặn việc ghi lại hóa đơn cùng nhà cung cấp, số hóa đơn và giá trị theo yêu cầu kiểm soát của bài.

### 2.2. Các khóa không được gộp làm một

HOLD-08 chặn đơn mua mới tại M01. Trưởng mua chỉ phê duyệt nhận nốt 40 chiếc trên PO-08, không mở lại quyền đặt mới.

Khóa thanh toán được kiểm soát độc lập cho đến khi hoàn tất xác minh ngày 16/06. Người đề nghị đổi ngân hàng không được tự gỡ khóa. Đến ngày 16/06 không có nghĩa hệ thống tự mở khóa theo lịch; phải có bằng chứng xác minh và quyết định đúng thẩm quyền.

Nhánh thử riêng chỉ chặn IV-81 yêu cầu IV-82 vẫn có thể được đưa vào đề xuất thanh toán nếu không còn khóa cấp đối tác và đã thỏa các điều kiện khác. Không hiểu yêu cầu này là lệnh trả tiền ngay hoặc bỏ qua ngày đến hạn.

### 2.3. Các khoản không dùng để giải thích sai lệch IV-81

- IN-08 là hóa đơn cước mua 1.000.000 đồng của VC-01, được nhận ngày 15/06 và phân bổ cho cả lô theo tình huống. Đây không phải một chiếc HH-08 bổ sung trên IV-81.
- Cước giao khách của VC-02 là khoản độc lập, không cộng vào đơn giá mua 100.000 đồng khi kiểm tra hóa đơn hàng của NCC-08.
- Hàng khách trả lại trong chu trình bán không phải hàng NCC-08 giao thêm.
- Giá mua ban đầu trong ca chính không thay đổi. Không có dữ kiện nào cho phép kết luận đã phát sinh một mức giá mua mới.

## 3. Hiểu đúng trạng thái trước khi tính chênh lệch

### 3.1. Bốn câu hỏi cần trả lời đầu tiên

1. Đây là bản nhập thử, bản nháp hoặc chứng từ đang chờ hoàn thiện, hay đã có số chứng từ hạch toán?
2. Nếu đã ghi sổ, khóa nằm ở lý do sai lệch hóa đơn, dòng công nợ, hay dữ liệu thanh toán cấp đối tác?
3. Phạm vi khóa là một hóa đơn, một tài khoản công ty, hay hoạt động mua mới tại tổ chức mua?
4. Tại thời điểm kiểm tra, còn lý do nào khác chưa được xử lý?

Không chỉ nhìn trạng thái hiển thị ở danh sách. Cần mở chi tiết chứng từ, tham chiếu kế toán nếu có, lịch sử PO và log xử lý để xác nhận.

| Trạng thái cần phân biệt | Điều cần chứng minh | Không được tự suy ra |
|---|---|---|
| Bản nháp sai 61 chiếc | Chưa có ghi sổ tài chính của bản sai | Đã phát sinh phải trả 6.100.000 đồng |
| Hóa đơn đã ghi sổ, bị chặn do sai lệch | Có chứng từ và lý do chặn cụ thể | Hóa đơn chưa tồn tại hoặc không còn công nợ |
| Khóa thanh toán riêng IV-81 | Phạm vi chỉ chứng từ được chỉ định | Mọi hóa đơn của NCC-08 đều bị khóa |
| Khóa thanh toán cấp đối tác | Đúng phạm vi công ty và phương thức kiểm soát | Gỡ khóa hóa đơn là đủ để trả tiền |
| Khóa mua mới HOLD-08 | Đơn mới bị ngăn, đơn cũ xử lý theo phê duyệt | Tự hủy PO-08 hoặc xóa công nợ cũ |
| Hóa đơn đã được giải phóng | Không còn khóa ngăn ở lớp đã xét | Ngân hàng đã chi tiền |

SAP có thể cho ghi một hóa đơn vượt dung sai trên rồi chặn thanh toán; vì vậy “bị chặn” và “không ghi sổ” không đồng nghĩa. Cơ chế tổng quát này không thay đổi quy tắc riêng của bài: **bản sai 61 chiếc phải được giữ ở nháp, không được hạch toán trong ca chính**. Xem [SAP Help: Blocking Invoices](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/7870b6531de6b64ce10000000a174cb4.html).

### 3.2. Điểm dừng an toàn

Nếu không xác định được đã ghi sổ hay chưa, chưa chọn phương án “sửa số”, “lập lại” hoặc “đảo”. Trước hết ghi nhận số nội bộ, số tham chiếu nhà cung cấp, trạng thái và chứng từ kế toán liên quan.

Không nhập một hóa đơn mới chỉ vì bản cũ chưa xuất hiện trong đề xuất thanh toán. Bản cũ có thể đã ghi sổ và đang bị khóa.

## 4. Lập bảng đối chiếu ba chứng từ

### 4.1. Cố định thời điểm kiểm tra

Đối với phép thử 61 chiếc, chọn trạng thái ngay sau GR-81 ngày 04/06, trước khi ghi IV-81 đúng và trước GR-82. Không dùng 100 chiếc đặt mua để thay cho 60 chiếc đã nhận tại mốc này.

Ghi rõ hệ thống thử đang dùng đối chiếu hóa đơn theo phiếu nhận hàng hay theo đơn mua. Nếu áp dụng GR-based invoice verification, lưu quan hệ với đúng GR-81 và các giao nhận tiếp theo được hỗ trợ. Không tự bật cờ này trong ca đang phân tích.

Khi đọc lịch sử, tách:

- Lượng PO đã đặt.
- Lượng nhận thực tế đã ghi, kể cả các phiếu đảo hoặc trả nhà cung cấp nếu có.
- Lượng đã được lập hóa đơn, kể cả chứng từ điều chỉnh hợp lệ.
- Lượng đang nhập trên bản thử, chưa tính là đã hạch toán.

Ở mốc 04/06 của bài không có chứng từ đảo, trả nhà cung cấp hoặc hóa đơn trước đó. Vì vậy các số được dùng trực tiếp, không phải bù trừ thêm.

### 4.2. Bảng làm việc cần lập

| Chỉ tiêu | Nguồn bằng chứng | Giá trị tại mốc thử |
|---|---|---:|
| Lượng đặt | PO-08 | 100 chiếc |
| Giá đơn vị hợp lệ | Dòng HH-08 trên PO-08 | 100.000 đồng/chiếc |
| Lượng nhận đã ghi | GR-81 | 60 chiếc |
| Lượng đã lập hóa đơn trước bản thử | Lịch sử hóa đơn | 0 chiếc |
| Lượng còn được đối chiếu trong phép thử | GR-81 và lịch sử hóa đơn tại mốc chọn | Người học tính |
| Lượng nhập trên bản nháp | Bản thử IV-81 | 61 chiếc |
| Thành tiền bản nháp | Số lượng và đơn giá bản thử | Người học tính |
| Chênh lượng, chênh tiền tương ứng | Bảng tính đối chiếu | Người học tính |

Mã IV-81, GR-81, PO-08 là định danh nghiệp vụ của bộ dữ liệu. Nếu SAP cấp số nội bộ khác, lưu cả hai; không khẳng định mã mẫu này phải là số chứng từ SAP.

### 4.3. Hai phép tính không thay thế nhau

**Đối chiếu số lượng:**

```text
Q_hợp_lệ = Q_nhận_được_đối_chiếu - Q_đã_lập_hóa_đơn
ΔQ       = Q_hóa_đơn - Q_hợp_lệ
Giá_trị_phần_lượng_vượt = ΔQ × P_PO
```

Công thức trên là bảng tính kiểm soát cho mốc thử được xác định, không thay toàn bộ thuật toán SAP trong mọi cấu hình. Phải kiểm tra đơn vị mua, đơn vị giá và phạm vi tham chiếu trước khi đưa số vào.

**Đối chiếu đơn giá:**

```text
P_hóa_đơn = A_hóa_đơn_hàng / Q_hóa_đơn
ΔP        = P_hóa_đơn - P_PO
Giá_trị_phần_chênh_giá = A_hóa_đơn_hàng - Q_hóa_đơn × P_PO
```

Chỉ dùng phần tiền hàng tương ứng, đã tách các khoản không thuộc đơn giá đang kiểm tra. Khi số lượng bằng 0, không chia để suy đơn giá; cần xác định đúng loại chứng từ và bản chất khoản tiền.

Có thể tự kiểm tra cách phân rã tổng lệch bằng:

```text
A_hóa_đơn_hàng - Q_hợp_lệ × P_PO
= (Q_hóa_đơn - Q_hợp_lệ) × P_PO
  + (A_hóa_đơn_hàng - Q_hóa_đơn × P_PO)
```

Nhờ vậy, một tổng tiền cao hơn không bị gán nhầm toàn bộ thành “giá nhà cung cấp tăng”.

## 5. Kiểm tra dung sai và thông báo đúng ngữ cảnh

### 5.1. Phần phải ghi nhận trong hồ sơ cấu hình

Trên hệ thống thử, ghi phiên bản S/4HANA, hình thức triển khai, company code thực tế và chức năng nhập hóa đơn đang dùng. TM01 là mã tổ chức của tình huống, chưa mặc nhiên là company code đã cấu hình sẵn trong SAP.

Kiểm tra quy tắc dung sai đang có hiệu lực, không chỉ ảnh chụp một ô số:

- Loại sai lệch đang được kiểm tra: số lượng hay giá.
- Có bật kiểm tra hay đang để không kiểm tra.
- Ngưỡng tuyệt đối và ngưỡng phần trăm liên quan.
- Đơn vị tiền của cấu hình và cách quy đổi nếu khác tiền chứng từ.
- Phạm vi company code và điều kiện áp dụng.
- Thông báo, mức xử lý và trạng thái sau khi mô phỏng hoặc kiểm tra.
- Lý do chặn phát sinh ở từng dòng và khóa thanh toán ở cấp chứng từ nếu có.

**Dung sai 0 trong đề là yêu cầu nghiệp vụ không chấp nhận phần lượng vượt.** Không kết luận “đã cấu hình đúng” chỉ vì một ô chứa số 0; phải chứng minh kiểm tra có hoạt động.

SAP phân loại dung sai số lượng và giá bằng các nhóm khóa khác nhau; ví dụ DQ/DW cho lượng và các khóa liên quan đến giá như PP. Cấu hình cụ thể phải đối chiếu với tài liệu của phiên bản, không đổi tất cả khóa về 0. Trong SAP GUI phù hợp có thể tra hoạt động Set Tolerance Limits qua OMR6; không coi mã giao dịch này là đường dẫn bắt buộc cho mọi bản Public Cloud. Xem [SAP Learning: Entering Invoices with Variances](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-with-variances-1).

### 5.2. Kết quả cần kiểm chứng, không chỉ thông báo

Nếu chỉ hiện cảnh báo nhưng người nhập vẫn có thể hạch toán 61 chiếc, hệ thống chưa chứng minh đáp ứng quy tắc “giữ nháp, chỉ ghi 60” của ca này.

Phân tích thành hai tầng:

1. **Kiểm tra chuẩn:** thông báo sai lệch và cơ chế chặn thanh toán nào đang hoạt động?
2. **Kiểm soát quy trình của bài:** ai được phép chuyển nháp sang ghi sổ và điều kiện nào ngăn bản sai?

Một khóa thanh toán tự động không tự biến thành một hàng rào cấm ghi sổ. Nếu thiết kế thử chỉ hỗ trợ ghi sổ rồi khóa, ghi rõ khoảng cách với yêu cầu của bài và đề nghị bổ sung hoặc sửa kiểm soát theo quy trình được duyệt. Không ghi sai rồi mô tả là đã đạt.

Theo [SAP Help: Setting Tolerances](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/8770b6531de6b64ce10000000a174cb4.html), cấu hình dung sai quyết định giới hạn kiểm tra sai lệch. “Không kiểm tra” không tương đương với yêu cầu kiểm tra chặt ở mức 0.

### 5.3. Trường hợp phát hiện sai đơn vị thay vì sai giá

Trước khi đề nghị đổi giá PO, kiểm tra:

- Đơn vị hàng và đơn vị giá có cùng cơ sở không.
- Đơn giá được niêm yết cho một chiếc hay cho một lượng quy ước khác.
- Tỷ lệ quy đổi trong PO và trong hóa đơn có nhất quán không.
- Người nhập có đưa tổng tiền vào ô đơn giá hay không.
- Tổng tiền đang so có bao gồm cước, thuế hoặc khoản khác ngoài tiền hàng hay không.

Bài TM-08 dùng đồng/chiếc, nên không có dữ kiện cho một tỷ lệ quy đổi mới. Nếu màn hình thử thể hiện khác, phải ghi nhận điều kiện thiết lập còn thiếu, không tự sửa dữ liệu mẫu để làm hết chặn.

## 6. Quy trình xử lý có kiểm soát

### Bước 1 — Khoanh vùng một hóa đơn và giữ bằng chứng

Lưu trạng thái bản thử trước sửa: tham chiếu IV-81, NCC-08, PO-08, GR-81, lượng 61, đơn giá 100.000, thành tiền và thông báo. Lưu người thực hiện cùng mốc thời gian.

Không chạy giải phóng hàng loạt cho cả nhà cung cấp chỉ để tìm xem bản nào hết khóa.

### Bước 2 — Đề nghị đúng người xác nhận nguyên nhân

| Vấn đề | Người hoặc bộ phận xác nhận | Bằng chứng cần có |
|---|---|---|
| Hàng đã nhận bao nhiêu | Kho hoặc người ghi nhận GR | Phiếu nhận và lịch sử PO tại mốc kiểm tra |
| Giá được chấp nhận | Mua hàng | Điều kiện giá PO và phê duyệt thay đổi nếu thực sự có |
| Số và nội dung hóa đơn gốc | Kế toán phải trả | Chứng từ nhà cung cấp, tham chiếu và lịch sử nhập |
| Quyền mua mới | Trưởng mua và người quản trị quy trình | Phạm vi HOLD-08, phê duyệt tiếp tục PO-08 |
| Quyền thanh toán và ngân hàng | Kiểm soát viên, người duyệt độc lập | Hồ sơ xác minh qua đầu mối đã đăng ký |
| Gỡ khóa riêng chứng từ | Người được phân quyền theo quy trình | Lý do đã xử lý, phạm vi gỡ và dấu vết lưu |

Trong bài này không có bằng chứng nhận chiếc thứ 61 tại mốc GR-81 và không có giá mua thay đổi. Không tạo phiếu nhận thêm hoặc nâng giá PO để hợp thức hóa một lỗi nhập.

### Bước 3 — Chọn nhánh sửa theo trạng thái thực

**Nhánh chính: bản sai chưa hạch toán.**

Giữ dấu vết bản nháp 61 để đối chiếu. Chuẩn bị bản đúng 60 chiếc theo chứng từ hợp lệ và quy trình kiểm soát của hệ thống thử. Trước khi ghi, xác nhận chỉ có một bản được phép ghi và không có bản IV-81 khác đã tạo công nợ.

Không cần lập credit memo chỉ để “xóa” công nợ của một bản nháp chưa từng tạo công nợ.

**Nhánh độc lập: phát hiện bản sai đã hạch toán.**

Đây là kiểm tra xử lý ngoại lệ trên một bản sao riêng, không phải diễn biến tiếp theo của ca chính. Không chỉnh trực tiếp nội dung lịch sử đã ghi sổ hay xóa chứng từ. Cần chọn phương án điều chỉnh hoặc đảo theo trạng thái chứng từ, kỳ, phê duyệt và tài liệu hợp lệ của nhà cung cấp.

Nếu đang chưa rõ chứng từ nào đã được bù trừ hoặc thanh toán, dừng ở việc khoanh vùng. Không lập thêm bản đúng rồi bỏ bản sai tồn tại.

### Bước 4 — Kiểm tra lại khóa sau khi nguyên nhân hết

Giải quyết dữ liệu không bảo đảm khóa đã tự biến mất. Mở lại trạng thái hóa đơn và kiểm tra từng lý do còn hiệu lực.

SAP cung cấp chức năng Release Blocked Invoices, có thể qua MRBR trong môi trường hỗ trợ hoặc ứng dụng Fiori tương ứng. Tái kiểm tra tự động xét các lý do sai lệch còn hợp lệ; khóa thủ công ở header là trường hợp phải xử lý riêng. Không dùng giải phóng tổng thể để che một lý do chưa được giải quyết. Xem [SAP Learning: Releasing Blocked Invoices](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/releasing-blocked-invoices-1).

Dù IV-81 hết khóa sai lệch, vẫn phải kiểm tra khóa cấp đối tác và kết quả xác minh ngân hàng. Hai người xác nhận hai lớp bằng chứng khác nhau, không gộp thành một thao tác “unblock”.

### Bước 5 — Đối chiếu công nợ trước đề xuất thanh toán

Bản đúng đã ghi phải xuất hiện đúng một lần trong công nợ. Đối chiếu tổng IV-81 và IV-82 với PO-08; giữ riêng hóa đơn VC-01.

Việc xuất hiện trong đề xuất thanh toán chỉ là một trạng thái kiểm tra. Chưa được ghi “đã trả” khi mới tạo đề xuất, mới duyệt lô hoặc mới có phản hồi tiếp nhận tệp.

## 7. Bộ phép thử người học phải thực hiện

Khôi phục bản sao về mốc được chỉ định trước mỗi phép thử độc lập. Không cộng kết quả của các nhánh vào ca chính.

| Mã thử | Điểm bắt đầu | Hành động thử | Điều cần quan sát |
|---|---|---|---|
| IVQ-01 | Sau GR-81, chưa ghi IV-81 | Nhập 61 chiếc ở giá PO | Phát hiện phần lượng vượt; bản sai không được ghi theo quy tắc bài. |
| IVQ-02 | Cùng mốc, bản đúng | Dùng 60 chiếc, đúng giá | Tiền hàng khớp; chỉ một hóa đơn đúng được ghi. |
| IVQ-03 | Sau khi IV-81 đúng đã ghi | Gửi lại cùng NCC, số hóa đơn và giá trị | Không tạo công nợ thứ hai. |
| IVQ-04 | Sau IV-81 đúng và GR-82 | Đối chiếu lượng còn lập IV-82 | Không dùng lại 60 chiếc đã được lập IV-81. |
| IVQ-05 | Nhánh riêng chỉ khóa IV-81 | Thử lập đề xuất có IV-82 | Xác nhận phạm vi khóa một chứng từ khi không còn khóa cấp đối tác. |
| IVQ-06 | Nhánh có khóa cấp đối tác | Bỏ khóa riêng IV-81 nhưng giữ khóa đối tác | Hóa đơn đúng số không được coi là đã đủ điều kiện thanh toán. |
| IVQ-07 | Thời điểm trước xác minh 16/06 | Người đề nghị thử tự gỡ khóa | Bị từ chối hoặc bị kiểm soát theo thiết kế đã duyệt; không được tự phê duyệt. |
| IVQ-08 | Bản sao kiểm tra giá | Giữ lượng đúng, đọc số tiền hóa đơn và giá PO | Chỉ kết luận chênh giá khi có dữ liệu chứng minh. |
| IVQ-09 | Bản sao đã có hóa đơn ghi sổ bị chặn | Chỉ giải quyết một trong nhiều lý do | Không kết luận toàn hóa đơn đã được giải phóng khi còn lý do khác. |
| IVQ-10 | Bản sao đã có một lần chi được xác nhận | Gửi lại thao tác xử lý cùng tham chiếu | Không thêm hóa đơn hoặc khoản chi chỉ vì thao tác được lặp lại. |

### 7.1. Yêu cầu đối với phép thử giá

TM-08 không cung cấp một hóa đơn hàng có giá mới. Vì vậy IVQ-08 không được tự tạo con số giá tăng rồi ghi vào kết quả ca chính.

Người học cần:

1. Trình bày công thức tính đơn giá từ tiền hàng và lượng.
2. Với bản nháp 61 ở đúng giá đã cho, xác định có hay không có chênh đơn giá.
3. Nêu những dữ liệu còn thiếu nếu muốn kiểm chứng lỗi giá trên hệ thống: tiền hàng thực tế, điều kiện giá được duyệt, đơn vị giá và dung sai giá áp dụng.
4. Nếu giảng viên cấp một biến thể giá riêng, đặt lại dữ liệu và ghi rõ là biến thể bổ sung; không thay kết quả TM-08.

Kết quả hợp lệ có thể là “chưa đủ dữ liệu để tính một chênh giá khác”, thay vì bịa một khoản chênh để có đủ cả hai loại lỗi.

### 7.2. Yêu cầu đối với phép thử hóa đơn trùng

Chuẩn bị cùng nội dung hóa đơn đã được ghi, không đổi số tham chiếu để né kiểm soát. Kiểm tra cả nhập tương tác và luồng tích hợp nếu đó là phạm vi hệ thống thử.

Cơ chế chống trùng trong SAP phụ thuộc sản phẩm, đường nhập và cấu hình kiểm tra. Không mặc định một khóa ba trường của bài đã được chuẩn SAP áp dụng y hệt ở mọi nơi. Ghi lại cờ kiểm tra ở nhà cung cấp, các trường thực sự được so và mức thông báo; bài yêu cầu ngăn tạo công nợ trùng. Xem [SAP Help: Check for Duplication of Invoice Entry](https://help.sap.com/docs/sap_erp/98eed63ea3a544af84eb972dc68b0e84/a971b6531de6b64ce10000000a174cb4.html).

Nếu chỉ cảnh báo nhưng vẫn tạo bản thứ hai, ghi nhận phép thử chưa đạt yêu cầu. Không mô tả cảnh báo như một bằng chứng chắc chắn đã chặn.

## 8. Mẫu hồ sơ phân tích để người học tự điền

```text
Mã tình huống: TM-08 / nhánh IV-81
Phiên bản, hình thức triển khai:
Company code, tổ chức mua:
Người thực hiện, thời điểm chốt dữ liệu:

Số nội bộ / tham chiếu NCC:
PO và dòng:
GR và dòng:
Kiểu đối chiếu hóa đơn:

Lượng đặt:
Lượng nhận đủ điều kiện:
Lượng đã lập hóa đơn trước bản thử:
Lượng hợp lệ còn lại:
Lượng đang nhập:
Đơn vị lượng / đơn vị giá:
Giá PO:
Tiền hàng hóa đơn:
Đơn giá tính lại:
Chênh số lượng:
Giá trị phần lượng vượt:
Chênh đơn giá:
Giá trị phần chênh giá:

Trạng thái nháp / đã ghi:
Số chứng từ kế toán nếu có:
Lý do sai lệch từng dòng:
Khóa chứng từ:
Khóa cấp đối tác:
Khóa mua mới:
Bằng chứng nguyên nhân:
Người xác nhận nghiệp vụ:
Quyết định và người duyệt:
Hành động sửa được phép:

Kết quả đọc lại:
Số hóa đơn duy nhất:
Công nợ còn mở:
Trạng thái thanh toán thực tế:
Những gì chỉ đọc tài liệu / những gì đã thử:
```

Không điền “PASS” hàng loạt khi chưa có ảnh hoặc log tương ứng. Một bước chưa chạy phải được ghi là chưa chạy, không lấy số kỳ vọng làm số quan sát.

## 9. Phần tự đối chiếu sau khi làm bài

### 9.1. Bản nháp 61 chiếc sai ở đâu?

Ở mốc sau GR-81, trước hóa đơn đầu tiên:

```text
Lượng hợp lệ = 60 - 0 = 60 chiếc
ΔQ = 61 - 60 = 1 chiếc
Tiền bản nháp = 61 × 100.000 = 6.100.000 đồng
Giá trị phần lượng vượt = 1 × 100.000 = 100.000 đồng
Đơn giá tính lại = 6.100.000 / 61 = 100.000 đồng/chiếc
ΔP = 100.000 - 100.000 = 0
```

**Kết luận:** 100.000 đồng là giá trị của một chiếc vượt, không phải chênh đơn giá. Bản sai bị giữ nháp theo yêu cầu của bài.

Giá trị bản đúng IV-81 là 60 × 100.000 = 6.000.000 đồng. Bản nháp sai không làm công nợ tăng thêm 100.000 đồng vì chưa được ghi sổ.

### 9.2. Vì sao 100 chiếc trên PO không làm bản nháp đúng?

Đơn mua cho biết cam kết mua tổng cộng, không chứng minh đã nhận 61 chiếc tại mốc kiểm tra. Khi chỉ có GR-81, phải giữ đúng cơ sở 60 chiếc.

Sau GR-82, phải đọc lại lịch sử. Với IV-81 đúng đã ghi, tổng nhận là 100 và lượng đã lập hóa đơn là 60, nên còn 40 chiếc để đối chiếu IV-82. Không dùng trạng thái ngày 07/06 để hợp thức hóa kết luận sai ở ngày 04/06.

Nếu cấu hình GR-based yêu cầu gắn hóa đơn với một phiếu nhận cụ thể, việc có thêm GR không đồng nghĩa phần chặn cũ được giải quyết bất kể liên kết chứng từ. Cần kiểm tra quan hệ tham chiếu thực tế.

### 9.3. Công nợ đúng của NCC-08

| Mốc kiểm soát | Phát sinh hóa đơn hàng đúng | Tổng phải trả hàng trước thanh toán |
|---|---:|---:|
| Sau IV-81 | 6.000.000 | 6.000.000 |
| Sau IV-82 | 4.000.000 | 10.000.000 |
| Sau một lần chi P1 được xác nhận và đối chiếu đúng | Không có hóa đơn mới | 0 |

Với giả định hóa đơn PO đúng giá và không thuế, có thể đối chiếu phần kế toán giản lược của hóa đơn là Nợ tài khoản trung gian GR/IR, Có phải trả NCC-08 cho giá trị hàng tương ứng. Không cần tự đặt số tài khoản. Không từ bút toán hóa đơn suy ra tồn kho được tăng thêm lần nữa.

IN-08 của VC-01 có phải trả riêng 1.000.000 đồng. Dòng P2/P2R xử lý khoản này không phải khoản bù cho một chiếc vượt trên IV-81. Tổng chi mô phỏng của PAY-08 có thể gồm cả hai nhà cung cấp, nhưng phần phải trả hàng NCC-08 vẫn là 10.000.000 đồng.

### 9.4. Bảng kết luận về các lớp khóa

| Điều đã xử lý | Điều vẫn cần kiểm tra |
|---|---|
| Sửa lượng IV-81 từ bản sai sang bản đúng | Bản đúng có bị ghi lại lần hai không |
| Hết lý do chặn sai lệch ở hóa đơn | Khóa thanh toán riêng và khóa cấp đối tác |
| Chỉ chặn IV-81 ở nhánh riêng | IV-82 có điều kiện khác ngăn đề xuất không |
| Duyệt nhận nốt PO-08 | Khóa đơn mua mới ở M01 vẫn giữ |
| Xác minh ngày 16/06 hoàn tất | Quyết định gỡ đúng phạm vi và tài khoản cũ đã xác minh |
| Hóa đơn được giải phóng | Đề xuất, phê duyệt lô, kết quả ngân hàng và bù trừ thực tế |

Tài liệu SAP về [Setting a Payment Block](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8308e6d301d54584a33cd04a9861bc52/976fbd534f22b44ce10000000a174cb4.html) mô tả khóa thanh toán theo company code. Khi kiểm chứng HOLD-08, phải lưu đúng lớp tổ chức, loại khóa và đường thanh toán đang xét; không suy phạm vi từ tên đối tác.

### 9.5. Nếu bản sai đã ghi sổ trên bản sao ngoại lệ

Không báo công nợ đúng là 10.000.000 trong khi hệ thống vẫn còn bản 6.100.000 cộng bản 4.000.000 chưa được xử lý. Chênh trên bản sao này phải được truy rõ đến chứng từ sai và phương án điều chỉnh được duyệt.

Không dùng cách nâng lượng nhận lên 101, mở ngưỡng dung sai hoặc ghi một khoản chiết khấu không có thật để làm bảng cân. Ca chính vẫn giữ 100 chiếc nhận và hai hóa đơn hàng tổng 10.000.000 đồng.

## 10. Lỗi thường gặp và cách phát hiện

| Lỗi phân tích | Dấu hiệu | Cách kiểm tra lại |
|---|---|---|
| So hóa đơn với toàn bộ lượng PO | 61 được cho là hợp lệ vì nhỏ hơn 100 | Chốt mốc GR-81 và trừ lượng đã lập hóa đơn. |
| Gọi mọi khoản lệch tiền là lỗi giá | Ghi 100.000 là chênh đơn giá | Tính lại 6.100.000 / 61. |
| Ghi hóa đơn rồi mới xét yêu cầu giữ nháp | Có chứng từ kế toán của bản sai | Tách cơ chế payment block khỏi điều kiện cấm ghi sổ. |
| Bỏ qua đơn vị giá | Giá có vẻ gấp nhiều lần nhưng không rõ cơ sở | Kiểm tra đơn vị, lượng định giá và quy đổi. |
| Dùng cước mua bù sai lệch hàng | IN-08 bị đưa vào IV-81 | Tách NCC-08 và VC-01, hàng và cước. |
| Gỡ khóa toàn nhà cung cấp | IV-82 cũng bị thay trạng thái ngoài phạm vi | Kiểm tra đối tượng và phạm vi từng thao tác. |
| Cho người đề nghị tự gỡ khóa | Không có phê duyệt độc lập | So quyền thao tác với vai trò trong hồ sơ. |
| Cho rằng gỡ chặn là đã thanh toán | Không có giao dịch ngân hàng hoặc bù trừ | Truy riêng các mốc đề xuất, duyệt, chi và đối chiếu. |
| Đổi tham chiếu để nhập lại | Cùng hóa đơn gốc có hai khoản phải trả | Truy số hóa đơn NCC cùng chứng từ nguồn, không chỉ số SAP. |
| Dùng ngày 07/06 sửa lý luận ngày 04/06 | Không còn dấu vết mốc phân tích | Lưu snapshot hoặc nhật ký theo từng thời điểm. |

## 11. Tiêu chí nghiệm thu hồ sơ

Hồ sơ đạt yêu cầu bài khi người đọc độc lập có thể kiểm tra được:

- Đúng một nguồn PO-08, đúng các GR-81/GR-82 và đúng NCC-08.
- Mốc phân tích bản sai là sau nhận 60 chiếc, trước hóa đơn đúng.
- Chỉ ra một chiếc vượt, trị giá 100.000 đồng, không có chênh đơn giá trong dữ kiện đã cho.
- Bản 61 được giữ nháp; không tạo thêm công nợ trong ca chính.
- IV-81 đúng 6.000.000 và IV-82 đúng 4.000.000 được ghi mỗi hóa đơn một lần.
- Thử gửi lặp không tạo hóa đơn hoặc lần chi thứ hai.
- Phân biệt được khóa sai lệch hóa đơn, khóa thanh toán và khóa mua mới.
- Không mở quyền đặt mới chỉ vì đã duyệt hoàn tất PO-08.
- Không dùng thay đổi tài khoản chưa xác minh, không cho người đề nghị tự phê duyệt.
- Không bịa một mức giá tăng để diễn giải bài có cả hai loại sai lệch.
- Nêu rõ phần đã thử trên hệ thống và phần chỉ phân tích từ tài liệu.

**Thông điệp chính:** chữa đúng nguyên nhân và đúng lớp trạng thái. Một hóa đơn hết chặn nhưng bị ghi hai lần, một PO bị sửa để khớp hóa đơn sai, hoặc một tài khoản bị mở rộng ngoài phạm vi đều không phải kết quả đúng.

## 12. Tài liệu SAP để đối chiếu khi thực hành

- [Blocking Invoices](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/7870b6531de6b64ce10000000a174cb4.html): phân biệt ghi sổ hóa đơn và chặn thanh toán.
- [Entering Invoices with Variances](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-with-variances-1): nhóm sai lệch và hoạt động cấu hình dung sai.
- [Setting Tolerances](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/8770b6531de6b64ce10000000a174cb4.html): ý nghĩa kiểm tra giới hạn sai lệch.
- [Releasing Blocked Invoices](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/releasing-blocked-invoices-1): tái kiểm tra lý do chặn và giải phóng theo phạm vi.
- [Check for Duplication of Invoice Entry](https://help.sap.com/docs/sap_erp/98eed63ea3a544af84eb972dc68b0e84/a971b6531de6b64ce10000000a174cb4.html): điều kiện kiểm tra hóa đơn nhập trùng.
- [Setting a Payment Block](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8308e6d301d54584a33cd04a9861bc52/976fbd534f22b44ce10000000a174cb4.html): kiểm tra phạm vi khóa thanh toán của đối tác.
