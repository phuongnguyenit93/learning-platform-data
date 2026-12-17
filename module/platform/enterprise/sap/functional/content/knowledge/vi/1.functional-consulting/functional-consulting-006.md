# Lập bản đồ liên kết giữa dữ liệu chủ, chứng từ vận hành và bút toán

Khi một số dư hoặc báo cáo trong SAP có vẻ sai, chỉ nhìn vào màn hình cuối cùng thường không đủ để tìm nguyên nhân. Một số tiền công nợ có thể bắt nguồn từ dòng hóa đơn, dòng hóa đơn tham chiếu một dòng đơn mua, còn giá, đơn vị tính hoặc cách phân loại vật tư lại liên quan đến dữ liệu chủ và thiết kế xác định tài khoản.

Bản đồ liên kết giúp trả lời có bằng chứng: **dữ liệu nào chi phối nghiệp vụ, chứng từ nào ghi nhận sự kiện, và bút toán nào phản ánh giá trị của sự kiện đó**. Đây là công cụ làm việc của SAP functional khi cấu hình, kiểm thử và xác định sai lệch giữa tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics.

Bài học sử dụng một chuỗi mua hàng nhập kho với dữ liệu giả định. Các bút toán và quan hệ được giải thích trong phạm vi giả định đã nêu; không xem chúng là mô tả mặc định cho mọi loại nghiệp vụ hoặc mọi hệ thống SAP.

## 1. Ba lớp cần nối với nhau

| Lớp | Vai trò | Ví dụ |
|---|---|---|
| Dữ liệu chủ và tổ chức | Mô tả đối tượng, phạm vi và thuộc tính dùng trong xử lý | Nhà cung cấp, vật tư, đơn vị tính, mã công ty, nhà máy, thông tin định giá |
| Chứng từ vận hành | Ghi nhận yêu cầu hoặc sự kiện của quy trình | Đơn mua, chứng từ nhận hàng, hóa đơn mua, đơn bán, giao hàng, lệnh sản xuất |
| Bút toán và dữ liệu giá trị | Phản ánh tác động tài chính hoặc kiểm soát chi phí theo thiết kế | Hàng tồn kho, công nợ, tài khoản trung gian, chi phí theo đối tượng |

Ba lớp có liên quan nhưng không thay thế nhau.

- Một đơn mua được tạo chưa có nghĩa là công nợ đã phát sinh.
- Một chứng từ kho có số lượng không tự cho biết tài khoản nào đã được ghi nhận.
- Một bút toán có cùng số tiền với hóa đơn chưa chứng minh rằng nó thuộc đúng hóa đơn.
- Một dữ liệu chủ đang có giá trị đúng chưa chứng minh rằng chứng từ quá khứ đã được tạo từ cùng giá trị đó.

Bản đồ cần chỉ ra **loại quan hệ** và **khóa truy vết**, không chỉ vẽ các hộp nối nhau.

## 2. Xác định câu hỏi và phạm vi trước khi vẽ

Không có một bản đồ duy nhất phù hợp với mọi vấn đề. Trước hết, xác định điều cần giải thích.

| Câu hỏi | Phạm vi bản đồ cần có |
|---|---|
| Vì sao hóa đơn ghi vào tài khoản trung gian này? | Dòng hóa đơn, dòng đơn mua, loại nghiệp vụ, dữ liệu và quy tắc xác định tài khoản có liên quan, bút toán |
| Vì sao lượng nhận và lượng hóa đơn khác nhau? | Lịch sử nhận hàng, hóa đơn, hủy/điều chỉnh, đơn vị tính và trạng thái |
| Vì sao chi phí vào sai trung tâm chi phí hoặc lệnh? | Nguồn phân bổ, dữ liệu gán đối tượng trên chứng từ, quy tắc dẫn xuất và bút toán chi phí |
| Vì sao hàng đã xuất nhưng chưa có doanh thu trong báo cáo đang xem? | Giao hàng/xuất kho, hóa đơn bán, trạng thái ghi sổ, kỳ và phạm vi của báo cáo |

Ghi rõ bốn giới hạn:

1. **Đối tượng:** dòng đơn mua nào, vật tư nào, khách hàng hoặc nhà cung cấp nào.
2. **Tổ chức:** mã công ty, nhà máy, kho hoặc phạm vi cần đối chiếu.
3. **Thời điểm:** dữ liệu đến thời điểm nào; dùng ngày chứng từ, ngày ghi sổ hay thời điểm xử lý.
4. **Loại tác động:** số lượng, giá trị, công nợ, số dư trung gian hoặc chi phí theo đối tượng.

Nếu không cố định thời điểm, hai người có thể lấy hai ảnh chụp dữ liệu khác nhau rồi kết luận hệ thống sai. Một hóa đơn ghi sổ sau khi báo cáo kho được trích xuất có thể giải thích chênh lệch mà không cần sửa cấu hình.

## 3. Phân biệt các loại liên kết

### 3.1. Liên kết tham chiếu chứng từ

Đây là quan hệ xác định chứng từ sau dựa vào chứng từ trước, ví dụ một dòng nhận hàng tham chiếu một dòng đơn mua.

Cần lưu nguồn, đích và mức chi tiết. “Có cùng số đơn mua” chưa đủ nếu một đơn có nhiều dòng. “Có cùng vật tư” càng không đủ vì nhiều giao dịch có thể sử dụng cùng vật tư, cùng ngày và cùng giá trị.

### 3.2. Liên kết dữ liệu chủ với chứng từ

Dòng chứng từ có thể dùng mã nhà cung cấp, mã vật tư, đơn vị tính hoặc đối tượng phân bổ. Bản đồ cần ghi thuộc tính nào được tham chiếu, thuộc tính nào được sao chép vào chứng từ và thuộc tính nào được xác định lại tại sự kiện xử lý.

Không phải mọi trường hiển thị trên chứng từ đều phản ánh dữ liệu chủ hiện tại. Địa chỉ, điều khoản thanh toán, đơn vị hoặc thuộc tính liên quan có thể đã được lưu tại thời điểm tạo hoặc được thay đổi hợp lệ trên chứng từ. Cách xử lý cụ thể cần xác nhận trong hệ thống đang dùng.

### 3.3. Liên kết sự kiện vận hành với bút toán

Sự kiện có tác động giá trị tạo ra hoặc liên quan đến chứng từ kế toán theo thiết kế. Bản đồ phải sử dụng tham chiếu nguồn để nối, thay vì ghép theo số tiền.

Một chứng từ vận hành có thể sinh nhiều dòng kế toán. Một hóa đơn có thể bao gồm nhiều dòng nguồn, thuế, khoản phụ phí hoặc các phần phân bổ. Tùy quy trình và phạm vi sổ, quan hệ cũng có thể phức tạp hơn một chứng từ nguồn nối một chứng từ kế toán.

### 3.4. Liên kết xác định và dẫn xuất

Một thuộc tính không nhất thiết chứa sẵn tài khoản cuối cùng. Ví dụ, tài khoản hàng tồn kho có thể được xác định bằng sự kết hợp giữa thuộc tính định giá của vật tư, phạm vi tổ chức, loại nghiệp vụ và cấu hình liên quan.

Vì vậy, không viết đơn giản:

```text
Mã vật tư → tài khoản hàng tồn kho
```

Nên mô tả:

```text
Vật tư và thuộc tính định giá có hiệu lực
+ phạm vi tổ chức áp dụng
+ loại sự kiện nghiệp vụ
+ quy tắc xác định tài khoản đang áp dụng
→ tài khoản thực tế trên bút toán
```

Những yếu tố cụ thể phải được xác nhận theo thiết kế. Sơ đồ này là cách tổ chức điều tra, không phải một công thức cấu hình chung cho tất cả trường hợp.

## 4. Chọn khóa và mức chi tiết

Một bản đồ đáng tin cậy phải phân biệt được các đối tượng trong phạm vi dữ liệu đang xem.

| Đối tượng | Thông tin định danh nên giữ |
|---|---|
| Dữ liệu chủ | Mã đối tượng và phạm vi tổ chức áp dụng cho thuộc tính cần kiểm tra |
| Dòng đơn mua hoặc đơn bán | Số chứng từ và số dòng, cùng ngữ cảnh hệ thống cần thiết |
| Chứng từ nhận/xuất hàng | Số chứng từ, năm và số dòng theo cách định danh của hệ thống |
| Hóa đơn nghiệp vụ | Định danh hóa đơn, năm hoặc phạm vi liên quan và số dòng |
| Chứng từ kế toán | Mã công ty, năm tài chính, số chứng từ và số dòng |
| Dòng dữ liệu theo sổ hoặc tiền tệ | Bổ sung sổ, loại tiền hoặc chiều dữ liệu khi nguồn báo cáo phân biệt các chiều này |

Các tên trường và định dạng định danh phụ thuộc nguồn dữ liệu. Khi thiết kế báo cáo hoặc truy vấn, cần ánh xạ sang trường thực tế của nguồn được phép sử dụng; không suy rằng các mã hiển thị giống nhau là cùng một đối tượng.

Hai nguyên tắc quan trọng:

- **Giữ khóa nguồn gốc.** Không bỏ số dòng hoặc năm chỉ để bảng nhìn gọn hơn.
- **Giữ mức chi tiết trước khi cộng gộp.** Chỉ tổng hợp sau khi đã biết mỗi dòng đại diện cho điều gì.

Nếu lấy dữ liệu từ nhiều hệ thống hoặc môi trường, bổ sung định danh hệ thống/môi trường. Số chứng từ trong môi trường kiểm thử không được ghép với dữ liệu sản xuất chỉ vì có cùng chuỗi ký tự.

## 5. Mẫu bản đồ thực hành

Một sơ đồ giúp nhìn quan hệ tổng thể; một bảng đi kèm giúp kiểm chứng quan hệ đó.

| Thành phần | Nội dung cần ghi |
|---|---|
| Nút nguồn và nút đích | Đối tượng cụ thể, không chỉ tên phân hệ |
| Ý nghĩa liên kết | Tham chiếu, sao chép thuộc tính, xác định tài khoản hoặc ghi nhận giá trị |
| Khóa nối | Trường hoặc tổ hợp khóa dùng để xác minh |
| Quan hệ số lượng dòng | Một-một, một-nhiều hoặc nhiều-nhiều |
| Trạng thái được tính | Chứng từ ghi sổ, nháp, bị hủy, đảo hoặc đã thay thế |
| Đại lượng đối chiếu | Số lượng và đơn vị; số tiền và loại tiền |
| Thời điểm | Ngày ghi sổ, thời điểm trích xuất hoặc hiệu lực dữ liệu |
| Bằng chứng | Màn hình, báo cáo, dữ liệu xuất hoặc nguồn kiểm tra được phê duyệt |

Không cần đưa mọi trường dữ liệu lên hình vẽ. Giữ sơ đồ đủ đơn giản để nhìn luồng, còn bảng cung cấp chi tiết phục vụ kiểm tra.

## 6. Tình huống: một dòng đơn mua, hai lần nhận và một hóa đơn

### 6.1. Dữ kiện và giả định

Doanh nghiệp mua vật tư để nhập kho. Dùng bộ mã minh họa sau:

| Dữ kiện | Giá trị |
|---|---|
| Mã công ty | C100 |
| Nhà máy / kho | P01 / K01 |
| Nhà cung cấp | NCC01 |
| Vật tư | VT01 |
| Đơn mua | PO01, dòng 10 |
| Số lượng đặt | 100 chiếc |
| Đơn giá | 120.000 VND/chiếc |
| Lần nhận thứ nhất | GR01, nhận 60 chiếc |
| Lần nhận thứ hai | GR02, nhận 20 chiếc |
| Hóa đơn | IV01, ghi sổ 70 chiếc, cùng đơn giá |

Các giả định giới hạn tình huống:

1. Dữ liệu tổ chức và dữ liệu chủ hợp lệ; các chứng từ dùng cùng một đơn vị tính và VND.
2. Đây là mua nhập kho có định giá; giá trị nhận bằng số lượng nhận nhân 120.000 VND.
3. Không có thuế, vận chuyển, chiết khấu, chênh lệch giá, ngoại tệ hoặc định giá lại.
4. Không có tồn đầu kỳ, xuất dùng, trả hàng, hủy chứng từ hoặc nghiệp vụ khác của vật tư trong phạm vi đối chiếu.
5. Hai lần nhận và hóa đơn đã ghi sổ, nằm trong cùng phạm vi kỳ và được lấy tại cùng thời điểm đối chiếu.
6. Hóa đơn tham chiếu PO01/dòng 10. Bài không giả định có phân bổ được lưu giữa từng lượng hóa đơn và từng lần nhận.
7. Tài khoản được gọi theo chức năng; số hiệu tài khoản phải xác nhận theo hệ thống tài khoản của doanh nghiệp.

Các mã PO01, GR01 và IV01 chỉ là nhãn dữ liệu học tập, không phải định dạng số chứng từ bắt buộc trên SAP.

### 6.2. Sơ đồ quan hệ

```mermaid
flowchart LR
    S[Nhà cung cấp NCC01] -->|đối tác trên đơn| P[PO01 - dòng 10]
    M[Vật tư VT01 và thuộc tính liên quan] -->|vật tư trên dòng| P
    O[C100 - P01 - K01] -->|phạm vi tổ chức| P
    P -->|tham chiếu dòng mua| G1[GR01 - 60 chiếc]
    P -->|tham chiếu dòng mua| G2[GR02 - 20 chiếc]
    P -->|tham chiếu dòng mua| I[IV01 - 70 chiếc]
    G1 -->|nguồn ghi sổ| A1[Kế toán A01]
    G2 -->|nguồn ghi sổ| A2[Kế toán A02]
    I -->|nguồn ghi sổ| A3[Kế toán A03]
```

Hình thể hiện hai chứng từ nhận cùng tham chiếu một dòng mua và một hóa đơn cũng tham chiếu dòng đó. Hình không khẳng định IV01 đã được hệ thống phân bổ chính xác bao nhiêu chiếc cho GR01 hoặc GR02.

Nếu doanh nghiệp cần đối chiếu đến từng lần nhận, phải kiểm tra hệ thống có lưu quan hệ đó không và quan hệ được tạo theo cơ chế nào. Không tự gán “nhận trước thì được lập hóa đơn trước” chỉ vì đó là cách giải thích thuận tiện.

### 6.3. Bảng liên kết dữ liệu chủ

| Đối tượng | Thuộc tính cần kiểm tra | Nơi kiểm tra trên chuỗi |
|---|---|---|
| NCC01 | Đối tác, phạm vi sử dụng và dữ liệu kế toán có liên quan | Nhà cung cấp trên đơn mua, hóa đơn và công nợ |
| VT01 | Đơn vị tính, thông tin định giá liên quan | Dòng mua, dòng nhận, giá trị hàng tồn |
| C100 | Phạm vi kế toán và các thuộc tính áp dụng | Mã công ty trên hóa đơn và bút toán |
| P01 / K01 | Phạm vi vận hành và vị trí lưu kho | Dòng nhận và dữ liệu tồn kho |
| Quy tắc xác định tài khoản | Cách chọn tài khoản cho nhận hàng và hóa đơn | Tài khoản thực tế trên A01–A03 |

Nhà cung cấp có thể được quản lý thông qua mô hình đối tác kinh doanh hoặc cách tổ chức dữ liệu khác tùy hệ thống. Bản đồ nên giữ đúng đối tượng và trường của hệ thống đang dùng, thay vì áp một cách gọi kỹ thuật cho tất cả môi trường.

Đối với công nợ, cũng cần phân biệt chi tiết nhà cung cấp với tài khoản tổng hợp liên quan trên sổ cái. Không xem chúng là hai khoản nợ độc lập để cộng lại.

### 6.4. Bảng chứng từ vận hành

| Chứng từ | Tham chiếu | Số lượng | Đơn giá | Giá trị |
|---|---|---:|---:|---:|
| PO01/10 | NCC01, VT01 | 100 chiếc | 120.000 | 12.000.000 VND |
| GR01 | PO01/10 | 60 chiếc | Theo giả định định giá | 7.200.000 VND |
| GR02 | PO01/10 | 20 chiếc | Theo giả định định giá | 2.400.000 VND |
| IV01 | PO01/10 | 70 chiếc | 120.000 | 8.400.000 VND |

Không cộng giá trị đơn mua với giá trị nhận và hóa đơn để gọi là “tổng giá trị giao dịch”. Chúng mô tả các giai đoạn khác nhau của cùng chuỗi, không phải ba khoản giá trị độc lập.

### 6.5. Bảng liên kết bút toán

| Nguồn | Chứng từ kế toán minh họa | Dòng theo chức năng | Nợ | Có |
|---|---|---|---:|---:|
| GR01 | A01 | Hàng tồn kho | 7.200.000 | — |
| GR01 | A01 | Trung gian nhận hàng/nhận hóa đơn, gọi tắt GR/IR | — | 7.200.000 |
| GR02 | A02 | Hàng tồn kho | 2.400.000 | — |
| GR02 | A02 | GR/IR | — | 2.400.000 |
| IV01 | A03 | GR/IR | 8.400.000 | — |
| IV01 | A03 | Công nợ phải trả NCC01 | — | 8.400.000 |

A01–A03 là nhãn minh họa. Khi lấy bằng chứng thật, phải dùng đầy đủ khóa kế toán, nguồn tham chiếu và các chiều dữ liệu cần thiết.

Trong tình huống này, tạo đơn mua chưa tạo bút toán sổ cái thực tế. Nếu hệ thống có theo dõi cam kết, không trộn số liệu cam kết với bút toán thực tế nêu trên.

### 6.6. Kiểm tra bằng các quan hệ định lượng

**Theo lượng:**

```text
Tổng lượng nhận = 60 + 20 = 80 chiếc
Lượng chưa nhận = 100 - 80 = 20 chiếc
Lượng đã nhận chưa lập hóa đơn = 80 - 70 = 10 chiếc
Tồn kho theo giả định không có nghiệp vụ khác = 80 chiếc
```

**Theo giá trị:**

```text
Tổng giá trị nhận = 7.200.000 + 2.400.000 = 9.600.000 VND
Giá trị hóa đơn = 8.400.000 VND
Chênh lệch nhận - hóa đơn = 1.200.000 VND
```

**Theo kế toán:**

```text
Hàng tồn kho: Nợ 9.600.000 VND
Công nợ NCC01: Có 8.400.000 VND
GR/IR: Có 9.600.000 - Nợ 8.400.000 = Có 1.200.000 VND
```

Số dư Có 1.200.000 VND của GR/IR giải thích được bằng 10 chiếc đã nhận chưa lập hóa đơn, nhân đơn giá 120.000 VND. Đây là phép đối chiếu đúng trong bộ giả định không chênh lệch giá và không có yếu tố bổ sung của bài.

Không áp trực tiếp công thức “số dư GR/IR bằng lượng còn lại nhân giá đơn mua” khi có chênh lệch giá, thuế, phụ phí, nhiều tiền tệ, điều chỉnh chỉ có giá trị hoặc thiết kế định giá khác. Khi đó bản đồ phải có thêm những dòng giải thích tương ứng.

## 7. Tránh nhân đôi số liệu khi nối nhiều quan hệ

Một lỗi thường gặp là nối hai danh sách chi tiết cùng thuộc một dòng đơn mua rồi cộng tổng ngay.

Trong tình huống này, PO01/10 có hai dòng nhận và một dòng hóa đơn. Nếu nối theo khóa đơn mua/dòng mua, dòng IV01 xuất hiện ở cả hai hàng:

| Dòng mua | Dòng nhận | Giá trị nhận | Hóa đơn lặp trên kết quả nối | Giá trị hóa đơn |
|---|---|---:|---|---:|
| PO01/10 | GR01 | 7.200.000 | IV01 | 8.400.000 |
| PO01/10 | GR02 | 2.400.000 | IV01 | 8.400.000 |

Cộng cột hóa đơn trong bảng này cho ra 16.800.000 VND, gấp đôi giá trị thật. Dữ liệu nguồn không sai; cách ghép đã làm thay đổi số lần xuất hiện của dòng.

Khi có hai dòng nhận và ba dòng hóa đơn, phép nối theo cùng dòng mua có thể tạo sáu tổ hợp. Nếu tiếp tục nối các dòng kế toán, mức nhân bản còn tăng thêm.

Cách xử lý phụ thuộc mục đích:

- Đối chiếu tổng theo dòng mua: tổng hợp nhận và hóa đơn riêng về cùng mức chi tiết rồi mới nối.
- Truy vết chứng từ: giữ hai nhánh chi tiết riêng và trình bày quan hệ, không cộng các dòng bị lặp như giao dịch độc lập.
- Đối chiếu từng lần nhận: dùng quan hệ phân bổ/tham chiếu thực tế nếu có; không tự tạo quan hệ từ một phép nối rộng.

Ví dụ mã giả, không phải tên bảng kỹ thuật SAP:

```text
Nhận_theo_dòng = Tổng_hợp(
    nhận_hàng_hợp_lệ,
    khóa = [mã_công_ty, đơn_mua, dòng_mua, đơn_vị, tiền_tệ],
    tính = [tổng_lượng_nhận_ròng, tổng_giá_trị_nhận_ròng]
)

Hóa_đơn_theo_dòng = Tổng_hợp(
    hóa_đơn_đã_ghi_sổ,
    khóa = [mã_công_ty, đơn_mua, dòng_mua, đơn_vị, tiền_tệ],
    tính = [tổng_lượng_hóa_đơn_ròng, tổng_giá_trị_hóa_đơn_ròng]
)

Đối_chiếu = Nối_hai_tổng_theo_cùng_khóa(
    Nhận_theo_dòng,
    Hóa_đơn_theo_dòng
)
```

Phải giữ cả trường hợp chỉ có nhận hoặc chỉ có hóa đơn, thay vì dùng phép nối làm mất một phía. Trước tổng hợp, chuẩn hóa đơn vị và tiền tệ nếu có quy tắc chuyển đổi được chấp thuận. Nếu chưa thể chuẩn hóa, giữ các nhóm riêng; không cộng các đại lượng khác đơn vị rồi gọi đó là tổng.

## 8. Xử lý thời điểm, trạng thái và hủy chứng từ

### 8.1. Tách ngày nghiệp vụ khỏi ngày ghi sổ

Một chứng từ có thể có ngày lập, ngày ghi sổ và thời điểm tạo khác nhau. Bản đồ phải nêu ngày nào được dùng cho câu hỏi đang giải quyết.

Ví dụ, báo cáo số dư sổ cái đến cuối tháng được so với toàn bộ lịch sử nhận hàng đến hôm nay sẽ tạo chênh lệch nếu có giao dịch sau cuối tháng. Để đối chiếu, cần cùng phạm vi thời gian và cùng cơ sở ngày.

### 8.2. Không chỉ lọc theo trạng thái cuối cùng một cách máy móc

Với chứng từ đã hủy, cần hiểu dữ liệu nguồn biểu diễn như thế nào:

- Có dòng gốc và dòng đảo với dấu ngược nhau không?
- Có cờ hủy trên dòng gốc và một chứng từ riêng không?
- Báo cáo đang xem đã tự loại hoặc bù trừ các dòng này chưa?

Nếu vừa loại dòng gốc vừa trừ thêm dòng đảo mà không hiểu quy ước, bạn có thể trừ hai lần. Hãy giữ liên kết gốc–hủy và xác định một quy tắc tính ròng nhất quán.

Một chứng từ nháp cũng không được cộng như chứng từ đã ghi sổ khi đối chiếu công nợ thực tế. Nếu mục tiêu là theo dõi khối lượng chờ xử lý, trình bày nó thành nhóm riêng với ý nghĩa rõ ràng.

### 8.3. Kiểm tra lịch sử dữ liệu chủ và cấu hình

Khi tài khoản thực tế khác tài khoản kỳ vọng, không chỉ mở dữ liệu chủ hiện tại rồi kết luận bút toán quá khứ sai.

Cần xem xét:

1. Thuộc tính nào đã có trên chứng từ nguồn tại thời điểm xử lý.
2. Dữ liệu chủ hoặc quy tắc dẫn xuất nào có hiệu lực khi ghi sổ.
3. Có thay đổi được phê duyệt giữa thời điểm ghi sổ và thời điểm kiểm tra không.
4. Có sửa tay hoặc ghi đè hợp lệ trên chứng từ không.

Lịch sử thay đổi và khả năng xem dữ liệu quá khứ phụ thuộc quyền và công cụ của hệ thống. Nếu thiếu bằng chứng, ghi rõ phần chưa xác nhận; không tái dựng lịch sử như một sự thật chỉ từ dữ liệu hiện tại.

## 9. Dùng bản đồ để điều tra sai lệch

Giả sử dữ liệu vận hành của tình huống vẫn cho thấy nhận 80 chiếc, hóa đơn 70 chiếc, nhưng báo cáo đang xem có GR/IR Có 2.400.000 VND.

Không vội sửa tài khoản hoặc điều chỉnh số dư. Đi theo một chuỗi kiểm tra có thể thu hẹp nguyên nhân:

1. **Xác nhận phạm vi báo cáo.** Đúng C100, đúng kỳ, đúng nguồn tiền tệ và cùng thời điểm chưa? Có giao dịch ngoài PO01/10 không?
2. **Xác nhận quan hệ nguồn.** A01, A02, A03 có thật sự liên kết với GR01, GR02, IV01 không?
3. **Kiểm tra trạng thái.** IV01 đã ghi sổ hay chỉ có bản nháp? Có bút toán đảo hoặc điều chỉnh liên quan không?
4. **Kiểm tra từng dòng giá trị.** Tổng Có GR/IR từ nhận và tổng Nợ từ hóa đơn trong phạm vi là bao nhiêu?
5. **Kiểm tra cách tổng hợp.** Báo cáo có bỏ một dòng, nối nhân bản, lấy sai chiều tiền tệ hoặc nhóm sai tài khoản không?
6. **Kiểm tra xác định tài khoản nếu cần.** Hóa đơn có ghi vào một tài khoản trung gian khác không, và vì sao?

Nếu A03 chỉ ghi Nợ GR/IR 7.200.000 VND trong khi hóa đơn nghiệp vụ theo phạm vi bài là 8.400.000 VND, chênh lệch 1.200.000 VND phải được lần theo các dòng hoặc chứng từ còn lại. Không kết luận thiếu bút toán trước khi kiểm tra liệu số tiền được phân bổ sang dòng khác, nằm ở phạm vi khác hoặc dữ liệu trích xuất bị thiếu.

Kết quả điều tra nên phân biệt:

| Nhóm nguyên nhân | Dấu hiệu cần bằng chứng |
|---|---|
| Sai phạm vi hoặc thời điểm | Hai nguồn không cùng tổ chức, ngày chốt, loại tiền hoặc đối tượng |
| Sai quan hệ/trích xuất | Nối nhầm khóa, thiếu dòng, nhân bản dòng |
| Chưa hoàn tất quy trình | Có nhận nhưng hóa đơn chưa ghi sổ, hoặc chứng từ đang chờ xử lý |
| Dữ liệu chủ/chứng từ không phù hợp | Sai đơn vị, sai đối tượng phân bổ, thuộc tính không đúng phạm vi |
| Quy tắc xác định hoặc cấu hình không phù hợp | Đầu vào đúng nhưng kết quả dẫn xuất khác yêu cầu được phê duyệt |
| Điều chỉnh hoặc ngoại lệ hợp lệ | Có bút toán và quyết định giải thích được chênh lệch |

Bản đồ chỉ dẫn nơi kiểm tra; bằng chứng mới quyết định nguyên nhân.

## 10. Mở rộng cách làm sang các quy trình khác

Không cần dùng lại nguyên sơ đồ mua hàng cho mọi phân hệ. Giữ cùng phương pháp và thay đúng đối tượng, sự kiện, đại lượng.

| Quy trình | Dữ liệu chủ/đầu vào cần xem | Chuỗi vận hành cần truy vết | Tác động giá trị cần xác nhận |
|---|---|---|---|
| Bán hàng | Khách hàng, vật tư, đơn vị, giá, phạm vi bán hàng | Đơn bán → giao hàng/xuất kho → hóa đơn | Hàng tồn, giá vốn, doanh thu, thuế và phải thu theo thiết kế |
| Sản xuất | Vật tư, cấu trúc sản phẩm, thông tin công đoạn và đối tượng chi phí | Lệnh → cấp phát/tiêu hao → xác nhận → nhập thành phẩm | Chi phí trên lệnh, hàng tồn, sản phẩm dở dang hoặc chênh lệch theo thiết kế |
| Kiểm soát chi phí | Trung tâm chi phí, lệnh, quy tắc phân bổ và nguồn phát sinh | Chứng từ chi phí → phân bổ hoặc kết chuyển có liên quan | Chi phí theo đối tượng, kỳ, nguồn và đối tượng nhận |
| Logistics | Vật tư, địa điểm, loại nghiệp vụ và đơn vị | Nhận/xuất/chuyển hàng cùng các chứng từ tham chiếu | Nghiệp vụ nào chỉ thay đổi vị trí, nghiệp vụ nào có tác động giá trị |

Ví dụ, chuyển hàng giữa hai vị trí không được tự mặc định tạo cùng bút toán như bán hàng. Trong sản xuất, không suy rằng nhập thành phẩm là doanh thu. Từng loại sự kiện phải được gắn với ý nghĩa giá trị đã thống nhất.

Đối với bán hàng, có thể có một đơn bán được giao nhiều lần và mỗi lần giao được lập hóa đơn theo cách khác nhau. Quan hệ một-nhiều và nguy cơ nhân đôi dữ liệu vẫn xuất hiện. Đối với kiểm soát chi phí, một dòng nguồn có thể được phân bổ sang nhiều đối tượng nhận; phải phân biệt tổng nguồn với tổng các phần đã phân bổ để không cộng hai lần.

## 11. Bài tập tự thực hành

Dùng một bộ dữ liệu độc lập, cùng giả định định giá và cùng đơn giá 120.000 VND/chiếc như phần minh họa. Không cộng số liệu vào PO01.

- Đơn mua PO02, dòng 10: 120 chiếc.
- Nhận GR11: 40 chiếc.
- Nhận GR12: 30 chiếc.
- Hóa đơn IV11: 50 chiếc, đã ghi sổ.
- Không có nghiệp vụ khác; dùng cùng mã công ty, đơn vị và VND.

Thực hiện trước khi xem phần đối chiếu:

1. Vẽ bản đồ dữ liệu chủ → dòng mua → hai lần nhận/hóa đơn → bút toán.
2. Chọn các khóa cần giữ để truy vết đến dòng kế toán.
3. Tính lượng chưa nhận, lượng đã nhận chưa lập hóa đơn, tồn kho, công nợ và số dư GR/IR.
4. Nếu nối hai dòng nhận với một dòng hóa đơn rồi cộng trực tiếp, giá trị hóa đơn bị trình bày thành bao nhiêu?
5. Có thể kết luận IV11 bao phủ toàn bộ GR11 và 10 chiếc của GR12 không? Cần thêm bằng chứng nào?

### Tự đối chiếu

```text
Giá trị đơn mua = 120 × 120.000 = 14.400.000 VND
Tổng lượng nhận = 40 + 30 = 70 chiếc
Giá trị nhận = 70 × 120.000 = 8.400.000 VND
Giá trị hóa đơn = 50 × 120.000 = 6.000.000 VND

Lượng chưa nhận = 120 - 70 = 50 chiếc
Lượng đã nhận chưa lập hóa đơn = 70 - 50 = 20 chiếc
Giá trị đã nhận chưa lập hóa đơn = 20 × 120.000 = 2.400.000 VND
```

Theo giả định không tồn đầu và không xuất kho, tồn là 70 chiếc trị giá 8.400.000 VND. Công nợ phát sinh là Có 6.000.000 VND. GR/IR có tổng Có 8.400.000 VND và tổng Nợ 6.000.000 VND, còn Có 2.400.000 VND.

Phép nối chi tiết không kiểm soát làm dòng IV11 xuất hiện hai lần, tạo tổng sai 12.000.000 VND thay vì 6.000.000 VND.

Không thể khẳng định hóa đơn bao phủ GR11 và một phần GR12 chỉ từ tổng lượng. Cần quan hệ tham chiếu hoặc phân bổ thực tế do hệ thống lưu, hoặc một quy tắc đối chiếu riêng được công bố rõ. Nếu không có quan hệ đến từng lần nhận, bản đồ chỉ chứng minh được quan hệ ở mức dòng mua và số lượng còn lại ở mức đó.

## 12. Kiểm tra chất lượng bản đồ trước khi sử dụng

Một bản đồ có thể dùng để trao đổi thiết kế và điều tra sai lệch khi đáp ứng các điều kiện sau:

- Mỗi nút có ý nghĩa nghiệp vụ và mức chi tiết rõ ràng.
- Mỗi cạnh giải thích được loại liên kết và khóa xác minh.
- Các quan hệ một-nhiều đã được nhận diện trước khi cộng tổng.
- Nguồn dữ liệu, trạng thái, thời điểm, đơn vị và tiền tệ được ghi đủ.
- Chứng từ gốc, chứng từ hủy và dữ liệu chưa ghi sổ được xử lý nhất quán.
- Mỗi tác động giá trị có thể lần ngược về nguồn, không chỉ trùng số tiền.
- Thuộc tính dữ liệu chủ hiện tại được phân biệt với dữ liệu có hiệu lực khi chứng từ được xử lý.
- Phần chưa đủ bằng chứng được đánh dấu là chưa xác nhận.

Giá trị của bản đồ nằm ở khả năng đi hai chiều: từ nghiệp vụ giải thích vì sao có bút toán, và từ số dư lần ngược để tìm dữ liệu cùng chứng từ đã tạo ra nó. Khi hai chiều này khớp nhau cả về tham chiếu, số lượng, giá trị và thời điểm, functional có cơ sở vững chắc để xác nhận quy trình hoặc khoanh vùng sai lệch.