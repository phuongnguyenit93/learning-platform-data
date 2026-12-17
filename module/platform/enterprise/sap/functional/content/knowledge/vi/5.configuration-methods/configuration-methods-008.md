# Thiết kế phương án xử lý khi cấu hình sai hoặc triển khai chưa đầy đủ

Khi một giao dịch SAP chạy sai sau thay đổi, sửa lại một giá trị cấu hình chưa chắc xử lý xong vấn đề. Chứng từ đã ghi sổ, số dư đã thay đổi, dữ liệu đã phân phối hoặc các hệ thống ngoài đã thực hiện có thể vẫn giữ tác động trước đó. Nếu triển khai mới chỉ vào một phần, việc import lại toàn bộ cũng có thể ghi đè những thay đổi hợp lệ khác.

SAP functional cần thiết kế một phương án bao phủ hai phần: **đưa quy tắc và điều kiện vận hành về đúng trạng thái**, đồng thời **xử lý những dữ liệu cùng giao dịch đã chịu ảnh hưởng**. Phương án phải có phạm vi, thứ tự, người thực hiện và bằng chứng đủ để xác nhận kết quả giữa mua hàng, bán hàng, sản xuất, logistics, tài chính và kiểm soát chi phí.

Bài học dùng tình huống ghi nhận sai tài khoản hàng tồn và một nhánh triển khai chưa đầy đủ. Các mã và số liệu là giả định học tập. Những thao tác sửa, hủy hoặc ghi lại chỉ được thực hiện trong môi trường cùng quy trình được giao, sau khi kiểm tra điều kiện cụ thể của chứng từ và công cụ.

## 1. Phân biệt lỗi thiết kế, lỗi cấu hình và lỗi triển khai

| Nhóm vấn đề | Bản chất | Ví dụ |
|---|---|---|
| Yêu cầu/thiết kế chưa đúng | Hệ thống làm đúng điều đã thiết kế nhưng thiết kế không đáp ứng nghiệp vụ | Quy tắc chỉ cảnh báo trong khi yêu cầu là dừng ghi sổ |
| Cấu hình nguồn sai | Giá trị hoặc quan hệ tại nguồn không khớp thiết kế được chấp nhận | Tổ hợp xác định tài khoản trỏ nhầm tài khoản |
| Triển khai thiếu/sai đích | Nguồn đúng nhưng đích chưa có đầy đủ hoặc đúng phiên bản | Request tiền đề chưa vào đúng client |
| Dữ liệu chủ/đầu vào không phù hợp | Quy tắc đúng nhưng dữ liệu đưa vào quyết định khác | Vật tư dùng valuation class hoặc đơn vị sai |
| Quyền/trạng thái/điều kiện nghiệp vụ | Không đủ điều kiện cho thao tác hiện tại | Kỳ chưa mở hoặc chứng từ đã có bước sau |
| Tích hợp/mở rộng | Luồng dữ liệu hoặc logic bổ sung làm thay đổi kết quả | Thông điệp được gửi lại tạo tác động lần hai |

Các nhóm có thể cùng tồn tại. Cần tìm bằng chứng cho từng nguyên nhân, không gộp tất cả thành “cấu hình lỗi”.

Ví dụ, nhận hàng vào tài khoản khác kỳ vọng có thể do quy tắc xác định, thuộc tính vật tư, phạm vi định giá hoặc một loại nghiệp vụ khác. Chưa được sửa tài khoản xác định trước khi biết chính tổ hợp nào đã tạo ra bút toán.

## 2. Xác định trạng thái thực tế trước khi chọn cách sửa

Thu tối thiểu các dữ kiện sau:

```text
Mục tiêu và hành vi sai:
Sản phẩm/phiên bản, hệ thống và client/ngữ cảnh:
Thời điểm triển khai và thời điểm bắt đầu thấy sai:
Đối tượng/khóa cấu hình, giá trị nguồn và giá trị đích:
Gói/phiên bản cùng trạng thái triển khai:
Dữ liệu chủ và đầu vào thực tế:
Chứng từ gốc, chứng từ sau, trạng thái và hệ thống ngoài liên quan:
Lượng, giá trị và đối tượng kế toán/chi phí bị ảnh hưởng:
Phạm vi chưa xác nhận:
```

Không dùng thời điểm báo lỗi thay cho thời điểm bắt đầu bị ảnh hưởng. Một cấu hình sai có thể đã tồn tại trước khi có giao dịch đầu tiên bộc lộ lỗi.

### 2.1. Ghi nhận việc đã hoàn tất và việc còn chờ

Mỗi sự kiện cần xác định một trong các trạng thái phù hợp: chưa chạy, đang chờ, đã tiếp nhận, đã ghi sổ, lỗi hoặc chưa xác nhận. Có mã chứng từ chưa đủ để biết trạng thái kế toán hoặc xử lý ở hệ thống khác.

Sau mất kết nối hoặc lỗi giao diện, kiểm tra giao dịch đã hoàn tất chưa trước khi làm lại. Một lần gửi lại có thể khiến cùng sự kiện được xử lý thêm nếu cơ chế chống trùng chưa được xác nhận.

### 2.2. Xác định phạm vi ảnh hưởng bằng dữ liệu

Dùng object/khóa bị đổi, khoảng thời gian, loại nghiệp vụ và các tổ chức liên quan để chọn chứng từ. Sau đó đối chiếu từng nhóm với bằng chứng.

Không lấy mọi chứng từ trong ngày làm danh sách lỗi, nhưng cũng không chỉ sửa chứng từ người dùng tình cờ báo. Cần phương pháp có thể giải thích vì sao một chứng từ nằm trong hoặc ngoài phạm vi.

Giữ khóa đầy đủ theo nguồn: hệ thống, company code, năm, số chứng từ và số dòng khi cần. Cùng một số hiển thị ở hai môi trường không có nghĩa là cùng giao dịch.

## 3. Hạn chế phát sinh thêm sai lệch trong đúng phạm vi

Nếu lỗi đang tiếp tục tạo số dư hoặc trạng thái sai, cần xác định cách ngăn phát sinh mới theo trách nhiệm của dự án. Phương án có thể là tạm dừng một tác vụ nền, chặn đúng nhóm giao dịch, giữ các thông điệp liên quan hoặc hướng dẫn bộ phận chưa thực hiện bước tiếp theo.

Không mặc định phải khóa toàn hệ thống. Chọn biện pháp theo phạm vi và bằng chứng, đồng thời ghi:

- Đối tượng/quy trình nào tạm dừng và ai thực hiện.
- Giao dịch nào được phép tiếp tục vì không đi qua lỗi.
- Dữ liệu đang chờ được giữ ở đâu, có định danh và thứ tự không.
- Điều kiện khôi phục hoạt động và người xác nhận.
- Ảnh hưởng vận hành trong thời gian xử lý.

Nếu chỉ là lỗi đọc báo cáo và chưa có tác động đến giao dịch, biện pháp có thể là đánh dấu phạm vi số liệu chưa được xác nhận cùng cách đối chiếu. Không tạo một gián đoạn vận hành rộng khi dữ kiện chưa đòi hỏi.

Biện pháp tạm thời không thay sửa nguyên nhân. Nó cần điểm kết thúc để không trở thành một quy trình ngoài thiết kế bị bỏ quên.

## 4. Chọn phương án theo hai trục: trạng thái hệ thống và giao dịch

| Trạng thái | Hướng xử lý cần đánh giá |
|---|---|
| Cấu hình chưa đúng, chưa có giao dịch bị ảnh hưởng | Sửa nguồn/triển khai đúng hoặc khôi phục cấu hình, rồi kiểm thử |
| Triển khai thiếu, chưa có giao dịch | Hoàn tất tiền đề và phần còn thiếu theo thứ tự phù hợp |
| Đã có dữ liệu chủ theo cấu hình sai | Sửa quy tắc và xử lý dữ liệu chủ/đích đã bị thay đổi |
| Đã có chứng từ nháp/chưa ghi sổ | Sửa hoặc tạo lại theo trạng thái, giữ dấu vết và kiểm tra không có tác động đã phát sinh |
| Đã có chứng từ và bút toán | Sửa hành vi tương lai cùng phương án xử lý chứng từ/số dư quá khứ |
| Đã có nhiều bước liên phân hệ hoặc hệ thống ngoài | Xử lý chuỗi phụ thuộc, không hủy một mắt xích độc lập |

Không tự coi mọi trường hợp đã ghi sổ đều phải hủy và làm lại. Có thể có phương án điều chỉnh hoặc nghiệp vụ bù trừ phù hợp. Quyết định cần dựa trên ý nghĩa sai lệch, trạng thái, công cụ được hỗ trợ và xác nhận của các chủ quy trình.

## 5. Sửa tiến, khôi phục cấu hình và sửa giao dịch là các việc khác nhau

### 5.1. Sửa tiến

Sửa tiến đưa cấu hình/dữ liệu về trạng thái mục tiêu mới rồi triển khai một bản sửa có kiểm soát. Cách này thường phù hợp khi yêu cầu đúng, đường triển khai tiếp tục khả thi và trạng thái hiện tại có thể được bổ sung/sửa mà không phủ nhận dữ liệu đã có.

Cần giữ thay đổi hợp lệ đã xuất hiện sau bản triển khai lỗi. Một gói sửa không nên âm thầm mang lại toàn bộ giá trị cũ chỉ vì được tạo từ một mẫu trước đó.

### 5.2. Khôi phục cấu hình trước đó

Khôi phục đặt các giá trị cần thiết về trạng thái trước theo phương án được xác nhận. Nó không đồng nghĩa có một nút rollback chung cho mọi transport.

Trước khôi phục, hỏi:

- Có biết chính xác giá trị trước và các phụ thuộc không?
- Có đối tượng tạo mới/xóa hoặc chuyển đổi dữ liệu không thể đơn giản đảo lại không?
- Những thay đổi hợp lệ khác dùng cùng object/khóa cần được giữ thế nào?
- Có giao dịch, dữ liệu chủ hoặc thông điệp đã đi qua trạng thái mới không?
- Khôi phục tại đích có được đồng bộ về nguồn quản lý để tránh bị triển khai lại sai không?

Không mặc định import request theo thứ tự ngược sẽ hoàn nguyên dữ liệu. Nội dung cùng cơ chế object quyết định kết quả, và chứng từ đã ghi sổ không tự bị đảo.

### 5.3. Sửa giao dịch đã bị ảnh hưởng

Tùy loại chứng từ và trạng thái, có thể cần hủy/đảo có tham chiếu, ghi lại, điều chỉnh hoặc quy trình nghiệp vụ khác. Kế toán, kho, bán hàng, sản xuất và bên tích hợp liên quan phải hiểu cùng một kết quả cần đạt.

SAP mô tả nguyên tắc chứng từ của goods movement: material document đã ghi sổ không được sửa trực tiếp lượng/di chuyển như một dòng dữ liệu thông thường; xử lý qua nghiệp vụ được hỗ trợ và giữ tham chiếu. [Nguồn: SAP Help — The Document Concept](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/b19bce0a4e5f4256b101ed2be62fa94b.html).

Không xóa dòng kế toán hoặc cập nhật bảng tồn trực tiếp để ép báo cáo khớp. Làm vậy có thể tách logistics khỏi tài chính và làm mất dấu vết điều chỉnh.

## 6. Lập chuỗi phụ thuộc trước khi hủy hoặc ghi lại

Ví dụ một lần nhận hàng có thể liên quan:

```text
Đơn mua
→ inbound delivery/tác vụ kho nếu có
→ goods receipt
→ kiểm tra chất lượng hoặc thay đổi loại tồn nếu có
→ hóa đơn
→ thanh toán
→ xuất dùng hoặc bán hàng từ lượng tồn đó.
```

Thứ tự xử lý phụ thuộc quy trình và trạng thái. Không khái quát “luôn hủy hóa đơn rồi hủy nhận hàng” hoặc “luôn hủy trực tiếp nhận hàng”.

SAP có tài liệu cho thấy khả năng đảo nhận hàng khi đã có hóa đơn và dùng GR-based invoice verification phụ thuộc thiết lập cụ thể. Điều này cần được kiểm tra, không dùng một trình tự hủy cố định cho mọi trường hợp. [Nguồn: SAP KBA 3333038 — đảo nhận hàng sau hóa đơn](https://userapps.support.sap.com/sap/support/knowledge/en/3333038).

Cần xác nhận:

- Chứng từ sau nào đã tồn tại và có thể xử lý thế nào.
- Lượng còn đủ, các thuộc tính lô/số sê-ri hoặc loại tồn có phù hợp không.
- Kỳ, ngày điều chỉnh và quyền có cho phép không.
- Có thông điệp hoặc tác vụ bên ngoài cần hủy/điều chỉnh tương ứng không.
- Bút toán đảo thực tế dùng tài khoản, giá và quan hệ nào trong bối cảnh này.

Không đổi cấu hình chỉ để cho phép một lần hủy nếu chưa có yêu cầu nghiệp vụ và đánh giá hệ quả của thay đổi kiểm soát đó.

## 7. Tình huống: nhận hàng ghi vào tài khoản tồn sai

### 7.1. Dữ kiện và phạm vi

Một cấu hình xác định tài khoản cho một tổ hợp tại C100/P100 được triển khai sai. Quy tắc đang chọn INV-W, trong khi thiết kế được xác nhận phải dùng INV-R.

| Dữ kiện | Giá trị |
|---|---|
| Vật tư / đơn vị | VT01 / chiếc |
| Plant/storage location | P100/S001 |
| Chứng từ nhận | GR01, tham chiếu PO01/dòng 10 |
| Lượng đã nhận | 100 chiếc |
| Đơn giá và giá trị định giá giả định | 50.000 VND/chiếc |
| Giá trị đã nhận | 5.000.000 VND |
| Tài khoản đang dùng | INV-W, một tài khoản tồn hợp lệ kỹ thuật nhưng sai phân loại mục tiêu |
| Tài khoản đúng | INV-R, đã được xác nhận cho tổ hợp này |
| Tài khoản trung gian | GR/IR theo thiết kế |

Giả định giới hạn ca:

1. Đây là mua nhập kho có định giá, giá trị bằng lượng nhân giá. Không thuế, phí, ngoại tệ, chênh lệch giá hoặc nghiệp vụ khác.
2. Tồn đầu bằng không; 100 chiếc vẫn còn đầy đủ tại P100/S001.
3. Chưa có hóa đơn, xuất dùng, hàng bán, kiểm tra chất lượng hoặc tác vụ kho ngoài phụ thuộc trong ca.
4. Ngày/kỳ, quyền và điều kiện xử lý phù hợp cho phương án thử đã được giao.
5. Bằng chứng đã loại trừ sai dữ liệu chủ, sai plant và sai loại nghiệp vụ; nguyên nhân là bản ghi cấu hình cụ thể.
6. Phương án hủy có tham chiếu dưới cấu hình hiện tại đã được kiểm tra trong môi trường thử: nó đảo đúng lượng và giá trị về tài khoản gốc INV-W/GR/IR như kỳ vọng. Không suy tính chất này cho các trường hợp khác.
7. Hai tài khoản chỉ là nhãn chức năng của bài, không phải số tài khoản cần tạo hay ghi sổ trực tiếp.

Nếu bất kỳ giả định nào không đúng, phải đánh giá lại phương án trước khi thực hiện; không bỏ chứng từ sau hoặc thay ngày để ép ca vào điều kiện đơn giản.

### 7.2. Trạng thái sai hiện tại

| Tài khoản | Nợ | Có |
|---|---:|---:|
| INV-W | 5.000.000 | — |
| GR/IR | — | 5.000.000 |

Logistics có 100 chiếc đúng nơi, nhưng phân loại tài khoản tồn không đúng thiết kế. Không tạo thêm một lần nhận 100 chiếc vào INV-R khi chưa xử lý tác động cũ; làm vậy có thể tăng tồn thành 200 chiếc và ghi giá trị lần hai.

### 7.3. So các lựa chọn

| Lựa chọn | Điểm cần đánh giá | Kết luận trong ca học tập |
|---|---|---|
| Chỉ sửa cấu hình cho lần nhận sau | Ngăn lỗi mới nhưng giữ 5.000.000 ở INV-W | Chưa xử lý đầy đủ ca đã phát sinh |
| Hủy có tham chiếu rồi sửa cấu hình và ghi lại | Điều kiện hủy, lượng, kỳ, tài khoản đảo và lịch sử | Chọn cho ca đơn giản này sau kiểm tra giả định |
| Điều chỉnh phân loại kế toán theo phương án khác | Cơ chế được phép, tài khoản chỉ cho phép tự động, đối chiếu logistics và trách nhiệm kế toán | Cần thiết kế riêng; không tự ghi trực tiếp chỉ từ bảng số |
| Khôi phục toàn bộ hệ thống | Phạm vi dữ liệu khác và tính phù hợp của biện pháp | Không phải hệ quả mặc định của một bản ghi sai |

Lựa chọn của bài chỉ minh họa cách ra quyết định. Một quy trình đã có nhiều bước sau có thể cần phương án khác, hoặc chỉ được điều chỉnh theo thiết kế kế toán cùng công cụ hỗ trợ.

## 8. Phương án được chọn cho tình huống tài khoản

### Bước 1 — Xác nhận danh sách ảnh hưởng và điểm tạm dừng

Khoanh đúng tổ hợp cấu hình và các nhận hàng trong thời gian sai. Trong dữ liệu bài, chỉ có GR01. Tạm giữ những tác vụ có thể phát sinh thêm nhận sai hoặc tiêu thụ lượng cần xử lý, theo phân công môi trường đào tạo.

Ghi trạng thái tồn, tài khoản, PO history và những bước sau chưa có. Đây là đường cơ sở để kiểm tra sau.

### Bước 2 — Xác nhận cơ chế đảo trước khi đổi cấu hình

Đọc tài liệu và thử phương án trên dữ liệu tương đương. Kiểm rằng reversal có tham chiếu sẽ đảo đúng INV-W cùng GR/IR trong chính bối cảnh này.

Không thay cấu hình trước rồi mặc định reversal sẽ tự tìm lại mọi tài khoản gốc. Thứ tự phải dựa trên hành vi đã kiểm chứng và phương án kỹ thuật/nghiệp vụ phù hợp.

### Bước 3 — Hủy/đảo GR01 bằng chức năng được hỗ trợ

Dùng tham chiếu chứng từ gốc, đúng lượng 100 và các thuộc tính liên quan. SAP mô tả tham chiếu original material document khi đảo goods movement, phục vụ truy vết và sao chép dữ liệu phù hợp. [Nguồn: SAP Learning — Introducing Goods Movements](https://learning.sap.com/courses/managing-inventory-movements-and-stock-transfers-in-sap-s-4hana-cloud-public-edition/introducing-goods-movements_ba906e87-54e8-4f56-837e-bde4d82599de).

Kỳ vọng riêng theo giả định đã kiểm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| GR/IR | 5.000.000 | — |
| INV-W | — | 5.000.000 |

Kết quả ròng của gốc và đảo: lượng 0, INV-W bằng 0 và GR/IR bằng 0 trong phạm vi ca. Giữ cả chứng từ gốc, chứng từ đảo và quan hệ giữa chúng.

Đây là điều chỉnh ghi nhận trong bài, không mô tả hàng đã thực sự được trả nhà cung cấp. Không đồng nhất một nghiệp vụ hủy kỹ thuật/nghiệp vụ của bản ghi với một luồng trả hàng vật lý khi thực tế khác.

### Bước 4 — Sửa đúng nguồn và triển khai bản sửa

Thay bản ghi xác định sai theo phương án đã được chấp nhận, giữ các tổ hợp khác. Ghi object/khóa, giá trị trước/sau, gói sửa và thứ tự phụ thuộc.

Đọc log cùng giá trị thực tại đích. Không chỉ sửa tay đích rồi để nguồn vẫn là INV-W, vì một lần triển khai sau có thể đưa sai trở lại.

### Bước 5 — Ghi nhận lại đúng nghiệp vụ

Sau khi xác nhận cấu hình mục tiêu, tạo GR02 tham chiếu PO01/dòng 10, nhận lại 100 chiếc trong phạm vi ca, tránh lặp sự kiện ngoài thiết kế.

| Tài khoản | Nợ | Có |
|---|---:|---:|
| INV-R | 5.000.000 | — |
| GR/IR | — | 5.000.000 |

Đọc lại lượng, giá trị và lịch sử đơn mua. Kết quả cuối cần là 100 chiếc ở P100/S001, không phải 200, và giá trị tồn đúng được phản ánh ở INV-R.

### Bước 6 — Tiếp tục hóa đơn khi bài cho phép

Nếu nhập hóa đơn đủ 100 chiếc, cùng giá và giả định:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| GR/IR | 5.000.000 | — |
| Phải trả NCC | — | 5.000.000 |

Sau đó GR/IR của chuỗi bằng 0, phải trả Có 5.000.000 VND. Phần này là bước tiếp theo được quy định, không phải điều kiện phải tạo hóa đơn chỉ để sửa lỗi tài khoản tồn.

## 9. Bảng đối chiếu trước và sau sửa

Các số giới hạn trong bộ dữ liệu; tài khoản INV-W/INV-R là số dư ròng liên quan chuỗi.

| Mốc | Lượng tồn | INV-W | INV-R | GR/IR |
|---|---:|---:|---:|---:|
| GR01 sai | 100 | Nợ 5.000.000 | 0 | Có 5.000.000 |
| Sau đảo GR01 | 0 | 0 | 0 | 0 |
| Sau GR02 đúng | 100 | 0 | Nợ 5.000.000 | Có 5.000.000 |
| Sau hóa đơn nếu thực hiện | 100 | 0 | Nợ 5.000.000 | 0 |

Đối chiếu thêm:

- Gốc/đảo/ghi lại đều có khóa và tham chiếu.
- PO không bị ghi nhận ròng 200 chiếc.
- Không có hóa đơn hoặc thông điệp trùng phát sinh ngoài bảng.
- Giá trị sửa không biến thành một khoản chi phí khác ngoài thiết kế.
- Báo cáo cùng thời điểm và cùng loại tiền/sổ được dùng.

Không dùng tổng số tiền Nợ mọi chứng từ làm “giá trị tồn cuối”. Dòng gốc, đảo và ghi lại cần được tính theo dấu cùng ý nghĩa, không cộng như ba tài sản độc lập.

## 10. Nhánh khác: triển khai chưa đầy đủ, chưa có giao dịch

Giả sử một môi trường test được mở rộng để dùng SP20 cho P200. Thiết kế cần:

1. SP20 đã được định nghĩa.
2. Quan hệ SP20–P200 và các quy tắc xác định liên quan.
3. Dữ liệu vật tư/đối tác tạo đúng plant, shipping conditions và loading group.
4. Quyền và các bước kho/tích hợp trong phạm vi.

Thực tế, chỉ phần quy tắc xác định được đưa sang; SP20 chưa có ở đích. Chưa có delivery hoặc bút toán liên quan.

Phương án cần làm:

- Xác nhận nội dung/phiên bản đã vào và phần thiếu bằng đọc lại đích cùng log.
- Xác nhận tiền đề trong nguồn có đúng và gói chứa nó đã sẵn sàng chưa.
- Triển khai tiền đề theo ràng buộc công cụ, xử lý lại phần phụ thuộc nếu cần.
- Chuẩn bị dữ liệu chủ và các bước tại đích còn thiếu.
- Tạo ca mới để kiểm shipping point, delivery và trạng thái xuất kho.

Không cần hủy chứng từ không tồn tại. Cũng không đổi vật tư sang plant khác chỉ để giao hàng chạy được khi yêu cầu là P200.

Nếu log không có lỗi kỹ thuật nhưng dữ liệu chủ chưa đủ, xử lý bước dữ liệu chủ. Không import lại cấu hình mù quáng. Ngược lại, nếu object import lỗi, không sửa dữ liệu chủ để che việc cấu hình chưa vào.

## 11. Đọc log và xử lý triển khai một phần

Trong bối cảnh transport log truyền thống, SAP phân biệt mã thành công, cảnh báo, lỗi từng object và lỗi nghiêm trọng. Log chi tiết mới cho biết đối tượng nào chịu ảnh hưởng. [Nguồn: SAP Help — Return Codes in the Transport Log](https://help.sap.com/saphelp_snc70/helpdata/EN/57/38e26c4eb711d182bf0000e829fbfe/content.htm?no_cache=true).

Một kế hoạch xử lý triển khai một phần cần ghi:

| Phần | Câu hỏi |
|---|---|
| Object đã áp | Khóa và giá trị thực tế hiện là gì? |
| Object lỗi/chưa áp | Lỗi do nội dung, tiền đề, quyền/công cụ hay điều kiện khác? |
| Gói triển khai sau | Có thay đổi hợp lệ nào đã dùng hoặc thay cùng khóa không? |
| Cách chạy lại | Reprocess, import lại, gói sửa hay hoạt động khác theo công cụ? |
| Phạm vi kiểm lại | Những nhánh nào phụ thuộc phần sửa? |

Không mặc định toàn bộ request thất bại hoàn toàn khi có một object lỗi, hoặc toàn bộ đã đúng khi phần tổng quan có trạng thái thuận lợi. Đọc log, object list và dữ liệu đích cùng nhau.

Nếu công cụ lỗi nghiêm trọng, người quản trị kỹ thuật xử lý phần công cụ. Functional tiếp tục xác định nghiệp vụ nào chưa sẵn sàng và dữ liệu nào cần kiểm sau khi khôi phục kỹ thuật.

## 12. Chuẩn bị gói sửa có thể kiểm tra

```text
Mã vấn đề và nguyên nhân đã xác nhận:
Phạm vi cấu hình/dữ liệu/chứng từ ảnh hưởng:
Trạng thái nguồn và đích tại thời điểm chốt:
Mục tiêu cuối về quy tắc, lượng, giá trị và trạng thái:
Phương án chọn cùng lý do:
Phương án không chọn và hạn chế liên quan nếu cần:
Bước tạm dừng/khôi phục tác vụ:
Thứ tự triển khai và phụ thuộc:
Xử lý giao dịch đã phát sinh:
Người thực hiện và người xác nhận từng phần:
Điều kiện bắt đầu, dừng và chuyển bước:
Ca kiểm thử/hồi quy, bằng chứng:
Phương án nếu sửa không đạt:
```

Nếu quy trình dự án yêu cầu một quyết định cuối trước triển khai hoặc điều chỉnh chứng từ, hoàn tất phân tích, dữ liệu, phương án và kết quả thử để người quyết định xem được một lựa chọn cụ thể. Không trình duyệt một đề nghị chung “rollback hệ thống” khi chưa biết đối tượng và số dư liên quan.

Trong phạm vi đã được giao, tiếp tục các bước chuẩn bị, đọc dữ liệu, đối chiếu và thử nghiệm cần thiết. Không tự thêm các lớp phê duyệt không có căn cứ vào công việc tra cứu hoặc sửa thử có thể đảo ngược.

## 13. Kiểm thử bản sửa và hồi quy theo nguyên nhân

| Nhóm kiểm thử | Mục đích | Ví dụ |
|---|---|---|
| Tái hiện có kiểm soát | Chứng minh hiểu đúng điều kiện gây sai | Đúng tổ hợp trước sửa cho ra INV-W trong môi trường thử |
| Ca bản sửa | Chứng minh hành vi mục tiêu | Cùng tổ hợp sau sửa cho ra INV-R |
| Dữ liệu lịch sử bị ảnh hưởng | Chứng minh xử lý ròng đúng | GR01 + đảo + GR02 chỉ còn tồn 100, INV-W bằng 0 |
| Hồi quy liên quan | Giữ các hành vi hợp lệ khác | Tổ hợp vật tư/plant không thuộc sửa vẫn chọn tài khoản đúng của nó |
| Gửi lại/khôi phục | Tránh trùng sau sự cố | Một sự kiện được reprocess không nhận hàng hai lần |
| Liên phân hệ | Đối chiếu nguồn đến giá trị | PO history, tồn kho, GR/IR, công nợ và các nhánh liên quan |

Không lặp mọi ca vô hạn. Chọn theo phạm vi thay đổi, phụ thuộc và những vấn đề còn chưa được giải thích. Khi bằng chứng đã đáp ứng tiêu chí, hoàn tất bàn giao cùng giám sát phù hợp.

Nếu ca sau sửa khác đầu vào ca trước, phải giải thích sự khác biệt. Không dùng một vật tư có valuation class khác rồi coi đã chứng minh cùng quy tắc được sửa.

## 14. Tính đến dữ liệu ngoài ERP và thời gian hiệu lực

Một bản sửa có thể tác động tới WMS, MES, cổng giao dịch hoặc báo cáo phân tích. Cần xác định:

- Sự kiện nào đã gửi, đã nhận, còn chờ hoặc đã được xử lý.
- Hủy/đảo có tạo sự kiện tương ứng không và bên nhận hiểu thế nào.
- Khóa gốc/điều chỉnh để ngăn xem một lần đảo là một giao dịch mới độc lập.
- Có dữ liệu cache/bản sao cần được cập nhật theo cơ chế hỗ trợ không.
- Báo cáo sẽ phản ánh thay đổi vào thời điểm nào.

Không xóa hàng đợi để làm log sạch khi chưa phân loại các sự kiện. Một thông điệp chưa xử lý có thể là dữ liệu hợp lệ cần tiếp tục sau bản sửa; một thông điệp cũ có thể không nên phát lại trên trạng thái mới.

Ngày có hiệu lực của cấu hình hoặc dữ liệu cũng phải gắn với giao dịch đang mở. Sửa hôm nay không tự chứng minh chứng từ quá khứ đã dùng cùng quy tắc mới hoặc phải được tính lại.

## 15. Phân công theo phần cần quyết định

| Bên | Trách nhiệm trong phương án |
|---|---|
| Functional | Liên kết nguyên nhân, dữ liệu, quy tắc, giao dịch và tiêu chí kiểm chứng |
| Chủ quy trình | Chốt hành vi vận hành cùng ngoại lệ và điều kiện sử dụng lại |
| Kế toán/kiểm soát chi phí | Xác nhận giá trị, tài khoản, kỳ, đối tượng và cách xử lý số dư |
| Kho/sản xuất/bán hàng | Xác nhận lượng vật lý, trạng thái thực hiện và chứng từ sau |
| Quản trị hệ thống/transport | Công cụ, route, triển khai và lỗi kỹ thuật |
| Tích hợp/dữ liệu | Ánh xạ, thứ tự thông điệp, dữ liệu nguồn–đích và chống trùng |
| Người kiểm thử | Chạy dữ liệu đã chốt, thu bằng chứng, ghi giới hạn kết luận |

Một người có thể đảm nhiệm nhiều vai trò theo tổ chức, nhưng nội dung trách nhiệm vẫn cần rõ. Không đẩy mọi quyết định sang đội kỹ thuật khi câu hỏi thực tế là phải giữ hay đảo một nghĩa vụ kế toán.

## 16. Bài tập tự đối chiếu

Dùng một tình huống độc lập:

- Đã nhận 80 chiếc, giá trị định giá 75.000 VND/chiếc, vào tài khoản tồn WRONG thay vì RIGHT.
- Tồn đầu bằng không; toàn bộ 80 chiếc còn tại đúng plant/storage location.
- Chưa hóa đơn, xuất dùng, giao hàng, chất lượng hoặc nghiệp vụ khác.
- Nguyên nhân cấu hình đã được xác nhận.
- Trong môi trường thử, cơ chế hủy có tham chiếu dưới trạng thái hiện tại được kiểm chứng đảo đúng tài khoản gốc; điều kiện khác phù hợp.
- Không thuế, phí, ngoại tệ hoặc chênh lệch.

Hãy trả lời trước khi xem đối chiếu:

1. Chỉ sửa cấu hình có xử lý giá trị đã ghi ở WRONG không?
2. Nếu nhận thêm 80 chiếc vào RIGHT mà không xử lý nhận cũ, lượng có nguy cơ thành bao nhiêu?
3. Nêu các mốc lượng và giá trị của phương án đảo–sửa–ghi lại trong bộ giả định.
4. Nếu phát hiện đã có hóa đơn cho 50 chiếc, có được dùng nguyên trình tự đơn giản không?
5. Sau ghi lại đúng và trước hóa đơn, GR/IR bằng bao nhiêu? Nó có phải lỗi còn lại không?

### Tự đối chiếu

```text
Giá trị nhận = 80 × 75.000 = 6.000.000 VND.
```

Chỉ sửa cấu hình điều chỉnh hành vi áp dụng sau đó; không tự chuyển 6.000.000 VND đã ghi khỏi WRONG. Nhận thêm mà không xử lý cũ có thể thành 160 chiếc và ghi giá trị tồn hai lần.

Trong phương án đã kiểm chứng của ca:

| Mốc | Tồn | WRONG | RIGHT | GR/IR |
|---|---:|---:|---:|---:|
| Nhận sai | 80 | Nợ 6.000.000 | 0 | Có 6.000.000 |
| Sau đảo tham chiếu | 0 | 0 | 0 | 0 |
| Sau sửa và ghi lại đúng | 80 | 0 | Nợ 6.000.000 | Có 6.000.000 |

Nếu đã có hóa đơn 50 chiếc, dữ kiện thay đổi và phải đánh giá lại chuỗi phụ thuộc, điều kiện đảo cùng giá trị. Không tự áp nguyên trình tự, cũng không đổi cấu hình cho phép hủy để vượt lỗi.

Trước hóa đơn, GR/IR Có 6.000.000 VND là kết quả phù hợp hàng đã nhận chưa có hóa đơn của ca, không phải bằng chứng tài khoản tồn vẫn sai.

## 17. Tiêu chí đóng phương án xử lý

Có thể xác nhận hoàn tất khi nguyên nhân đã được xử lý ở nguồn quản lý và đúng đích, các giao dịch bị ảnh hưởng được giải quyết với lịch sử rõ, lượng cùng giá trị khớp mục tiêu và các nhánh liên quan có bằng chứng kiểm thử.

Điều kiện vận hành lại phải được nêu theo phạm vi cụ thể. Các điểm còn mở, dữ liệu đang chờ và việc giám sát sau sửa cần có chủ sở hữu. Nhờ tách sửa quy tắc tương lai khỏi xử lý tác động đã phát sinh, functional có thể đưa quy trình về trạng thái đúng mà vẫn giữ được sự nhất quán giữa chứng từ logistics, bút toán và báo cáo chi phí.