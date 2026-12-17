# Đối chiếu công nợ và giao dịch nội bộ khi hai đơn vị ghi nhận khác kỳ

## 1. Mục tiêu và phạm vi bài học

Một khoản phải thu nội bộ đã có ở bên bán nhưng chưa có khoản phải trả tương ứng ở bên mua không nhất thiết là thiếu tiền hoặc sai giá. Hàng có thể đã chuyển quyền kiểm soát trước ngày khóa sổ, trong khi chứng từ nhận được ghi vào kỳ sau. Nếu chỉ so tổng của hai báo cáo mà bỏ qua kỳ, đối tác và thời điểm lấy dữ liệu, người đối chiếu có thể kết luận sai hoặc tạo thêm một khoản công nợ để “làm khớp”.

Sau bài này, người học cần làm được bốn việc:

1. Tách chênh lệch thời điểm ghi nhận khỏi sai số tiền, sai đối tác và thiếu dữ liệu.
2. Dựng bảng đối chiếu theo cùng kỳ, cùng phạm vi và cùng đơn vị tiền.
3. Truy một điều chỉnh cuối kỳ sang chứng từ nhận hàng kỳ sau, không ghi trùng hàng hoặc phải trả.
4. Phân biệt sửa sổ đơn vị, điều chỉnh dữ liệu báo cáo và loại trừ trong báo cáo hợp nhất.

Bài dùng tình huống giả lập **IC-08** của SAP Functional. Đây là thiết kế thực hành và phép đối chiếu số học, chưa phải kết quả chạy trên một hệ thống SAP. Các bút toán bên dưới là mô hình nghiệp vụ với tên tài khoản diễn giải; không phải mã tài khoản, định khoản pháp lý hay hướng dẫn hạch toán bắt buộc cho mọi doanh nghiệp. Khi thực hiện trong hệ thống thử, phải dùng chính sách kế toán, phiên bản SAP, phạm vi triển khai và quyền phê duyệt đã được xác nhận.

## 2. Dữ kiện độc lập IC-08

Chỉ dùng nhánh giao dịch nội bộ này; không cộng với giao dịch HH-08, phải thu KH-08 hoặc các ca vận tải của bộ dữ liệu thương mại.

| Thuộc tính | Dữ kiện của bài |
|---|---|
| Bên bán | Pháp nhân TM01 |
| Bên mua | Pháp nhân TM02 |
| Tham chiếu giao dịch | IC-08 |
| Hàng hóa | HH-IC, tách khỏi HH-08 |
| Số lượng | 10 chiếc |
| Giá chuyển giao | 200.000 đồng/chiếc |
| Giá trị phải đối chiếu | 2.000.000 đồng |
| Mốc khóa sổ | 23:59 ngày 30/06/2026, giờ Việt Nam |
| Điều kiện của bài thử | Quyền kiểm soát chuyển khi TM01 bàn giao cho nhà vận tải ngày 30/06 |
| Ghi nhận tại TM01 | Phải thu nội bộ 2.000.000 đồng ngày 30/06 |
| Lịch nguồn ban đầu của TM02 | Nhận hàng và ghi phải trả ngày 01/07 |
| Điều chỉnh đã được phê duyệt | Trước khóa tháng 6, TM02 bổ sung hàng đang chuyển và phải trả nội bộ, mỗi khoản 2.000.000 đồng |
| Xử lý khi nhận | Ngày 01/07 chuyển hàng đang đi đường sang tồn kho; nếu quy trình nhận tự ghi khoản phải trả thì hoàn nhập bút toán tạm trước ghi nhận chính thức |

Các giả định khác của ca chính: dùng VND; không có thuế, chiết khấu hoặc chênh lệch tỷ giá. Mốc chuyển quyền kiểm soát là **điều kiện đã cho của IC-08**, không được suy rằng mọi chuyến giao cho nhà vận tải đều có cùng kết luận.

Giá trị kiểm soát:

```text
10 chiếc × 200.000 đồng/chiếc = 2.000.000 đồng
```

Bài không cho giá vốn của TM01, tỷ lệ lãi nội bộ hoặc danh mục tài khoản thực tế. Vì vậy không được tự tính lợi nhuận nội bộ chưa thực hiện, không tự đặt giá trị loại trừ lãi trong tồn kho và không giả định số tài khoản kế toán.

## 3. Nhìn đúng bốn mốc thời gian

Cụm từ “ghi nhận khác kỳ” có thể che giấu nhiều vấn đề. Cần ghi riêng ít nhất bốn mốc thay vì chọn một cột ngày để dùng cho mọi phép kiểm tra.

| Mốc | Câu hỏi kiểm tra | Áp dụng cho IC-08 |
|---|---|---|
| Thời điểm nghiệp vụ | Sự kiện kinh tế nào đã xảy ra? | Bàn giao cho nhà vận tải ngày 30/06; nhận tại TM02 ngày 01/07 |
| Ngày chứng từ | Ngày trên chứng từ gốc là gì? | Lấy từ chứng từ thật của bài thử; không tự suy từ ngày nhập hệ thống |
| Ngày hạch toán và kỳ kế toán | Khoản đó nằm ở kỳ nào của sổ được so? | TM01 có phải thu tháng 6; lịch nguồn TM02 ban đầu ở tháng 7 |
| Mốc dữ liệu đối chiếu | Báo cáo đã bao gồm bút toán điều chỉnh và lần nạp nào? | Phải kiểm tra ảnh chụp trước hoặc sau điều chỉnh tháng 6 |

Nếu một bút toán được nhập lúc sáng 01/07 nhưng hợp lệ ở kỳ tháng 6 theo quy trình đã phê duyệt, thời điểm nhập và kỳ hạch toán vẫn là hai thông tin khác nhau. Ngược lại, một tệp được nhận ngày 30/06 không có nghĩa tất cả giao dịch trong tệp đều được ghi vào tháng 6.

Trong bài, gọi hai phạm vi so sánh là “tháng 6” và “tháng 7”. Không mặc định chúng luôn là kỳ kỹ thuật 006 và 007. Nếu doanh nghiệp dùng biến thể năm tài chính khác năm dương lịch, phải ánh xạ tháng 6 sang đúng năm/kỳ trước khi chọn bộ lọc.

### Phân biệt mốc khóa sổ nghiệp vụ và mốc chụp dữ liệu

Mốc 23:59 ngày 30/06 của bài là ranh giới kỳ cần kiểm tra. Thời điểm chạy đối chiếu là mốc kỹ thuật riêng. Một báo cáo tạo trước khi nạp điều chỉnh sẽ tiếp tục hiện lệch, dù sổ đơn vị đã được sửa.

SAP có các phạm vi số liệu trong ứng dụng **Reconciliation Balances**, chẳng hạn số của kỳ đến lần matching gần nhất; phải nhận biết phạm vi và thước đo tiền được chọn trước khi diễn giải chênh lệch. Không dùng một ảnh báo cáo cũ để kết luận rằng điều chỉnh mới không có tác dụng. [SAP Help: Reconciliation Balances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/68f41968f351435eb416acfecf8c4aa5.html?locale=en-US&state=PRODUCTION&version=2025.002)

## 4. Lập bảng đối chiếu trước khi sửa

### 4.1. Chuẩn hóa dấu và ý nghĩa của “chênh lệch”

Dùng hai cột giá trị dương để người học dễ theo dõi:

- **AR của TM01 với TM02:** giá trị phải thu nội bộ ở bên bán.
- **AP của TM02 với TM01:** giá trị phải trả nội bộ ở bên mua.

Quy ước riêng của bảng bài học:

```text
Chênh lệch = AR bên bán − AP bên mua
```

Đây là quy ước trình bày, không khẳng định mọi báo cáo SAP dùng cùng dấu. Khi đọc số dư Nợ/Có thô, một bên có thể mang dấu âm; cần chuyển đổi có kiểm soát trước khi so. Không cộng trị tuyệt đối hai bên thành 4.000.000 đồng rồi gọi đó là giá trị giao dịch.

### 4.2. Trạng thái tháng 6 trước điều chỉnh

| Chỉ tiêu tại mốc khóa tháng 6 | TM01 | TM02 |
|---|---:|---:|
| Phải thu nội bộ với bên còn lại | 2.000.000 | Không phải chỉ tiêu của bên mua trong phép so này |
| Phải trả nội bộ với bên còn lại | Không phải chỉ tiêu của bên bán trong phép so này | 0 |
| Hàng đang chuyển đã ghi ở bên mua | Không dùng để thay cho công nợ của TM01 | 0 |
| Hàng đã đến kho TM02 | Chưa đến | 0 chiếc |

Về dòng hàng của giao dịch, có 10 chiếc đang chuyển. Việc chúng chưa đến kho không xóa nghĩa vụ ghi nhận được xác lập theo điều kiện của bài.

```text
AR tháng 6 của TM01 = 2.000.000
AP tháng 6 của TM02 =         0
Chênh lệch          = 2.000.000
```

Chưa được đóng chênh lệch chỉ bằng lời giải thích “TM02 sẽ nhận ngày mai”. Lời giải thích phải dẫn tới cách xử lý được phê duyệt và có thể kiểm chứng tại đúng kỳ khóa.

### 4.3. Dòng đối chiếu tối thiểu

Một bảng làm việc tốt cần giữ các trường sau:

| Nhóm dữ liệu | Trường cần có |
|---|---|
| Phạm vi | Năm/kỳ, ledger hoặc version được dùng, loại tiền và đơn vị trình bày |
| Hai bên | Đơn vị báo cáo, đơn vị đối tác; ánh xạ pháp nhân với mã kỹ thuật |
| Dấu vết giao dịch | IC-08, HH-IC, số lượng 10, tham chiếu chứng từ hai bên |
| Thời gian | Ngày nghiệp vụ, ngày hạch toán, thời điểm nạp hoặc lấy báo cáo |
| Giá trị | AR, AP, chênh lệch theo quy ước dấu đã ghi rõ |
| Xử lý | Nguyên nhân, người phụ trách, điều chỉnh liên quan, người duyệt |
| Kết quả | Bản trước/sau điều chỉnh, điều kiện hoàn nhập và trạng thái xử lý tháng 7 |

Tên pháp nhân TM01/TM02 trong bài không tự động là company code hoặc consolidation unit của hệ thống. Lập ánh xạ và lưu bằng chứng thay vì gõ mã theo phỏng đoán.

## 5. Phân loại nguyên nhân: cùng số lệch, khác cách sửa

IC-08 có chênh lệch thời điểm đã được dữ kiện xác định. Trong thực tế thử nghiệm, vẫn phải loại trừ các khả năng khác trước khi ghi điều chỉnh.

| Loại chênh lệch | Dấu hiệu | Hướng kiểm tra |
|---|---|---|
| Khác kỳ | Một bên ở tháng 6, bên kia ở tháng 7 | Đối chiếu điều kiện chuyển quyền, kỳ và chứng từ tiếp theo |
| Sai tham chiếu | Hai bên đều có 2.000.000 nhưng không được ghép | Xem IC-08 có được truyền đúng, khác khoảng trắng hay nhầm mã |
| Sai đối tác | Có AP nhưng gán cho đơn vị khác | Truy dữ liệu nguồn và ánh xạ partner, không sửa số tiền để bù |
| Sai phạm vi | Một báo cáo chỉ tháng 6, một báo cáo lũy kế đến tháng 7 | Chọn lại cùng ranh giới kỳ và cùng cách cộng số dư |
| Sai đơn vị | Một báo cáo bằng đồng, bên kia bằng nghìn đồng | Chuẩn hóa đơn vị trước phép trừ |
| Trùng ghi nhận | AP tạm và AP chính thức cùng tồn tại | Truy liên kết hoàn nhập; không xóa một dòng để che lịch sử |
| Thiếu dữ liệu mới | Bút toán nguồn đã có nhưng bản đối chiếu chưa nạp | Kiểm tra lần lấy dữ liệu, chạy lại đúng luồng của môi trường thử |

**Không dùng dung sai 2.000.000 đồng để làm dòng IC-08 chuyển sang trạng thái chấp nhận.** Ca này yêu cầu chênh lệch sau xử lý bằng 0; nguyên nhân đã biết không biến số lệch thành một sai số nhỏ được bỏ qua.

Một số dư tổng bằng 0 cũng chưa chứng minh từng giao dịch khớp: hai sai lệch trái dấu có thể bù nhau. Phải giữ việc ghép theo cặp đơn vị và tham chiếu IC-08.

## 6. Điều chỉnh tháng 6 ở TM02

### 6.1. Cơ sở điều chỉnh

Dữ kiện đã xác nhận:

- Quyền kiểm soát chuyển ngày 30/06 theo điều kiện của bài thử.
- TM01 đã ghi phải thu 2.000.000 đồng.
- TM02 chưa ghi khoản tương ứng trong lịch nguồn tháng 6.
- Kế toán TM02 đã phê duyệt bổ sung hàng đang chuyển và phải trả nội bộ trước khóa kỳ.

Do đó, không cần tự chọn giữa “sửa TM01” và “sửa TM02” chỉ để đạt số 0. Hướng xử lý của ca này đã được chốt ở TM02, kèm bằng chứng và điều kiện xử lý kỳ sau.

### 6.2. Mô hình bút toán tháng 6

Bút toán diễn giải cho TM02:

| Bên | Nội dung tài khoản diễn giải | Số tiền |
|---|---|---:|
| Nợ | Hàng đang chuyển thuộc IC-08 | 2.000.000 |
| Có | Phải trả nội bộ TM01 thuộc IC-08 | 2.000.000 |

Phải giữ được quan hệ giữa hai dòng với IC-08, kỳ tháng 6, TM02 là đơn vị ghi và TM01 là đối tác. Việc có đưa chi tiết vật tư hay số lượng vào chính chứng từ kế toán hay theo dõi trong bảng phụ thuộc thiết kế hệ thống; bằng chứng nghiệm thu vẫn phải truy về đúng 10 HH-IC.

Không làm ba việc sau:

1. Không ghi nhận rằng 10 chiếc đã ở kho TM02 ngày 30/06.
2. Không tăng lại phải thu của TM01 vì bên này đã ghi 2.000.000 đồng.
3. Không thêm một khoản tiền chi hay thanh toán: bài chưa có sự kiện thanh toán IC-08.

### 6.3. Đối chiếu sau điều chỉnh

| Chỉ tiêu | Trước điều chỉnh | Thay đổi ở TM02 | Sau điều chỉnh |
|---|---:|---:|---:|
| AR của TM01 với TM02 | 2.000.000 | 0 | 2.000.000 |
| AP của TM02 với TM01 | 0 | +2.000.000 | 2.000.000 |
| Chênh lệch AR − AP | 2.000.000 | −2.000.000 | 0 |
| Hàng đang chuyển ở TM02, giá trị | 0 | +2.000.000 | 2.000.000 |
| HH-IC đã ở kho TM02 | 0 chiếc | 0 chiếc | 0 chiếc |

Điều chỉnh này không tạo thêm 10 chiếc ngoài lô đang đi đường. Nó bổ sung phần ghi nhận cuối kỳ của chính lô đó, không tạo một đơn mua hay một lần giao hàng mới.

### 6.4. Điều chỉnh nằm ở tầng nào?

Trong ca IC-08, yêu cầu là bổ sung đã duyệt của TM02. Khi thiết kế thao tác trong hệ thống thử, phải ghi rõ đó là bút toán sổ nguồn của TM02 hay điều chỉnh báo cáo được kiểm soát cho TM02; không để cả hai luồng cùng đưa thêm 2.000.000 đồng vào số báo cáo.

Nếu bài thử khác chỉ cho phép điều chỉnh ở tầng báo cáo tập đoàn, không được tuyên bố sổ AP nguồn của TM02 đã khớp. Phải trình bày riêng “sổ nguồn chưa điều chỉnh” và “số báo cáo sau điều chỉnh”. Đây là nguyên tắc phân biệt bằng chứng, không phải một phương án thay thế tự chọn cho dữ kiện đã phê duyệt của IC-08.

SAP cho phép lập group journal theo các thuộc tính như version, năm tài chính, kỳ, loại chứng từ và đơn vị hoặc cặp đơn vị; do đó cần lưu đúng tầng của chứng từ, không coi một group journal là bằng chứng sổ đơn vị đã được cập nhật. [SAP Help: Post Group Journal Entries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/1fbaf68fd4d148398d5f78fe699f530e.html)

## 7. Ngày 01/07: nhận hàng mà không tạo phải trả lần hai

Kết quả bắt buộc sau nhận của nhánh IC-08:

```text
Hàng đang chuyển còn lại = 0 chiếc, 0 đồng
Hàng HH-IC tại kho TM02  = 10 chiếc, 2.000.000 đồng
Phải trả nội bộ TM01    = một khoản ròng 2.000.000 đồng
```

“Một khoản ròng” là kết quả cần đối chiếu trong ca này. Không có nghĩa chỉ được phép có một dòng lịch sử: lịch sử có thể gồm bút toán tạm, hoàn nhập và ghi nhận chính thức, miễn liên kết đầy đủ và số dư không trùng.

### 7.1. Trường hợp luồng đã thiết kế chỉ chuyển từ hàng đang chuyển vào kho

Nếu hệ thống thử đã có cách giữ khoản phải trả tháng 6 và chỉ chuyển loại tài sản khi nhận hàng, mô hình tổng hợp là:

| Bên | Nội dung diễn giải | Số tiền |
|---|---|---:|
| Nợ | Hàng HH-IC tại kho TM02 | 2.000.000 |
| Có | Hàng đang chuyển IC-08 | 2.000.000 |

Khoản AP 2.000.000 đã có từ tháng 6 được giữ nguyên. Không ghi Có AP thêm 2.000.000 chỉ vì phát sinh một chứng từ nhận hàng.

Đây là mô hình giá trị tổng hợp; không khẳng định có thể dùng một bút toán FI thủ công để cập nhật số lượng kho trong mọi cấu hình SAP. Lượng và giá trị phải được kiểm tra theo đúng quy trình logistics/kế toán được hệ thống thử hỗ trợ.

### 7.2. Trường hợp quy trình nhận chính thức tự ghi khoản phải trả

Dữ kiện yêu cầu **hoàn nhập bút toán tạm trước khi ghi nhận chính thức** nếu quy trình nhận tự tạo khoản phải trả. Mô hình tổng hợp:

**Bước A — Hoàn nhập phần bổ sung tạm ở kỳ tháng 7, tham chiếu bản tháng 6**

| Bên | Nội dung diễn giải | Số tiền |
|---|---|---:|
| Nợ | Phải trả nội bộ TM01 | 2.000.000 |
| Có | Hàng đang chuyển IC-08 | 2.000.000 |

**Bước B — Thực hiện luồng nhận và ghi nhận chính thức đã được thiết kế**

Ở mức kết quả gộp, luồng này tăng hàng tại kho 2.000.000 và ghi phải trả 2.000.000. Trong SAP thực tế, có thể có các chứng từ và tài khoản trung gian như GR/IR; không được suy rằng mọi lần goods receipt đều trực tiếp ghi Có tài khoản phải trả nhà cung cấp. Cần truy đủ các chứng từ logistics, invoice và kế toán của chính cấu hình thử.

Bảng biến động ròng AP:

```text
AP đã chuyển sang đầu tháng 7 : +2.000.000
Hoàn nhập phần tạm tháng 6    : −2.000.000
Ghi nhận chính thức          : +2.000.000
AP sau cùng                  :  2.000.000
```

Bảng giá trị tài sản:

```text
Hàng đang chuyển đầu kỳ : 2.000.000
Giảm do hoàn nhập      : 2.000.000
Hàng đang chuyển cuối  :         0

Hàng tại kho tăng do nhận chính thức: 2.000.000
```

Không kết hợp cả phương án chuyển tài sản của mục 7.1 và toàn bộ chuỗi hoàn nhập/ghi chính thức của mục 7.2 cho cùng một lần nhận. Phải chọn luồng phù hợp với thiết kế đã phê duyệt rồi kiểm tra kết quả.

### 7.3. Hai lỗi điển hình của kỳ sau

| Lỗi | Hậu quả có thể thấy | Điều kiện chặn |
|---|---|---|
| Không hoàn nhập khoản tạm nhưng luồng chính thức vẫn tạo AP | AP tăng thành 4.000.000; có thể còn hàng đang chuyển bị treo | Đòi liên kết khoản tạm và chứng từ nhận trước khi duyệt hoàn tất |
| Hoàn nhập cả tự động và thủ công cho cùng khoản | AP hoặc hàng đang chuyển bị giảm hai lần | Kiểm tra lịch sử reversal, trạng thái và mã tham chiếu trước thao tác |

Chụp kết quả đối chiếu trước và sau lần nhận; không chỉ kiểm tra tổng cuối kỳ mà bỏ qua một lần ghi thừa rồi sửa không có dấu vết.

## 8. Áp dụng vào SAP ICMR và Group Reporting

**Intercompany Matching and Reconciliation (ICMR)** hỗ trợ đối chiếu giao dịch nội bộ. Matching là tìm các bản ghi có quan hệ với nhau; reconciliation là đánh giá số liệu hai bên trong cùng phạm vi và giải thích chênh lệch. Việc phát hiện hoặc gắn nhóm một chênh lệch không tự chứng minh rằng sổ nguồn đã được sửa.

Tài liệu Group Financial Close của SAP mô tả luồng từ matching, kiểm tra chênh lệch, điều chỉnh, phê duyệt đối chiếu đến elimination. Không rút gọn toàn bộ chuỗi đó thành một nút “match” duy nhất. [SAP Help: Group Financial Close](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/4bd4e6f16fde424cac273a8ffd4ce3e6.html?locale=en-us)

Tên ứng dụng, nội dung có sẵn và luồng nạp phụ thuộc bản SAP cùng phạm vi đã kích hoạt. Các bước dưới đây là thứ tự kiểm chứng nghiệp vụ, không phải cam kết mọi hệ thống đều có cùng màn hình.

### 8.1. Chốt hợp đồng dữ liệu

Trước khi chạy đối chiếu trong môi trường thử, lập một bản phạm vi:

- Mã kỹ thuật nào đại diện TM01 và TM02.
- Trường nào giữ đơn vị đối tác và tham chiếu IC-08.
- Bên bán dùng những tài khoản hoặc FS item nào cho phải thu nội bộ; bên mua dùng những tài khoản hoặc FS item nào cho phải trả.
- Đang đối chiếu dữ liệu nguồn kế toán hay dữ liệu hợp nhất đã nhận các điều chỉnh.
- Năm/kỳ, ledger hoặc version, currency và đơn vị hiển thị.
- Bản dữ liệu trước điều chỉnh và bản sau điều chỉnh; thời điểm cập nhật từng bên.

Thiếu partner có thể làm dữ liệu không vào cặp TM01–TM02 đúng mong muốn. Nếu cả hai bên cùng bị bộ lọc loại ra, chênh lệch 0 của một bảng rỗng không phải là bằng chứng khớp.

### 8.2. Dựng đường đi của bằng chứng

```mermaid
flowchart TD
    A[IC-08: bàn giao 30/06] --> B[TM01: AR tháng 6 là 2.000.000]
    A --> C[TM02: lịch nguồn nhận 01/07]
    B --> D[Đối chiếu tháng 6: lệch 2.000.000]
    C --> D
    D --> E[Phê duyệt bổ sung hàng đang chuyển và AP tại TM02]
    E --> F[Nạp hoặc lấy lại đúng phạm vi sau điều chỉnh]
    F --> G[AR 2.000.000 - AP 2.000.000 = 0]
    G --> H[Phê duyệt kết quả đối chiếu]
    E --> I[Theo dõi nhận hàng 01/07 và xử lý khoản tạm]
    H --> J[Kiểm tra loại trừ ở tầng hợp nhất riêng]
```

Mỗi mũi tên cần có dấu vết: số chứng từ, người duyệt, tham chiếu, lần chạy hoặc bản xuất. Một sơ đồ được vẽ đúng không thay thế cho bằng chứng thực hiện.

### 8.3. Kiểm tra matching và số dư trong cùng phạm vi

Trong môi trường có ICMR, dùng reconciliation case và matching method phù hợp đã được cấu hình; không tự mặc định một mã chuẩn chắc chắn có sẵn. Khi hệ thống có ứng dụng **Reconciliation Balances**, chọn cùng cặp đơn vị, năm/kỳ và thước đo tiền. Lưu cả bộ lọc lẫn kết quả.

Với IC-08, kiểm tra theo trình tự:

1. Bản tháng 6 trước điều chỉnh phải chỉ ra AR 2.000.000 và AP 0.
2. Mở chi tiết để xác nhận AR thuộc IC-08, không thuộc giao dịch khác.
3. Truy chứng từ bổ sung của TM02 và đối tác TM01.
4. Kiểm tra dữ liệu của lần đối chiếu sau đã bao gồm chứng từ này.
5. Xác nhận AP 2.000.000 và chênh lệch về 0.
6. Kiểm tra báo cáo vẫn chứa cả hai phía, không bị đổi bộ lọc để che một phía.

Không lấy dòng AP tháng 7 ghép vào phạm vi tháng 6 rồi ghi nhận rằng hai sổ cuối tháng 6 đã khớp. Có thể dùng dòng tháng 7 như **bằng chứng hỗ trợ xác định nguyên nhân**, nhưng không thay cho điều chỉnh tháng 6 đã được yêu cầu.

### 8.4. Đóng đối chiếu có trách nhiệm

Lưu giải thích “khác kỳ”, chứng từ bổ sung, người kiểm tra và điều kiện xử lý khi nhận ngày 01/07. Tách trạng thái số dư đã khớp với công việc tiếp theo: tại tháng 6, hàng vẫn đang chuyển và chuỗi hoàn nhập/nhận tháng 7 còn phải theo dõi.

Ứng dụng **Manage Reconciliation Close** của SAP hỗ trợ xem và giải trình chênh lệch để đóng đối chiếu kỳ. SAP cũng phân biệt số tại thời điểm đóng với số mới nhất khi dữ liệu mới xuất hiện; vì vậy không coi trạng thái đã đóng là bảo đảm dữ liệu sẽ không đổi nữa. [SAP Help: Manage Reconciliation Close](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/26167a064a84434589dd9e997a2204e7.html?locale=en-US&state=PRODUCTION&version=2025.002)

Nếu bản nạp sau đóng làm thay đổi IC-08, xử lý theo quy trình tái kiểm tra/phê duyệt của môi trường thử. Không sửa âm thầm tệp bằng chứng cũ.

## 9. Đối chiếu không phải loại trừ hợp nhất

Sau điều chỉnh tháng 6:

- TM01 vẫn có quyền đòi TM02 2.000.000 đồng ở sổ đơn vị.
- TM02 vẫn có nghĩa vụ trả TM01 2.000.000 đồng.
- Ở góc nhìn tập đoàn, đây là số dư nội bộ giữa hai đơn vị thuộc phạm vi hợp nhất giả định của bài.

SAP mô tả interunit elimination là loại các khoản tương hỗ như phải thu/phải trả nội bộ và giao dịch nội bộ trong góc nhìn hợp nhất. Đây là bước khác với sửa chênh lệch do ghi nhận lệch kỳ. [SAP Help: Reclassification-Based Interunit Elimination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/5eef55b0da37467287c52bf0ac1e8a0a.html?locale=en-US&state=PRODUCTION&version=2025.002)

Mô hình loại trừ công nợ ở tầng hợp nhất, khi hai đơn vị cùng thuộc phạm vi cần loại trừ:

| Bên | Chỉ tiêu hợp nhất diễn giải | Số tiền |
|---|---|---:|
| Nợ | Phải trả nội bộ của TM02 | 2.000.000 |
| Có | Phải thu nội bộ của TM01 | 2.000.000 |

Mô hình này cho thấy hướng loại số dư; thực thi SAP cần đúng rule, document type, FS item, partner và tầng chứng từ đã cấu hình. Không áp dụng bút toán loại trừ này vào sổ AP nguồn của TM02 như một khoản thanh toán.

Ba giới hạn phải ghi rõ:

1. **Loại trừ công nợ không xóa lô đang chuyển.** Không ghi giảm hàng đang chuyển 2.000.000 chỉ vì AR và AP đã bị loại ở báo cáo tập đoàn.
2. **Khớp công nợ không đồng nghĩa mọi chỉ tiêu nội bộ đã được loại.** Doanh thu, chi phí và hàng tồn có thể cần các công việc hợp nhất riêng.
3. **Chưa đủ dữ liệu tính lãi nội bộ chưa thực hiện.** Bài không cho giá vốn bên bán. Không suy lãi bằng 2.000.000 đồng, cũng không kết luận lãi bằng 0 chỉ vì chưa được cung cấp.

Bằng chứng nghiệm thu phải chỉ ra đang xem “trước loại trừ” hay “sau loại trừ”. Nếu lấy AR nguồn trước loại trừ so với AP sau loại trừ, sẽ tạo ra chênh lệch giả.

## 10. Kiểm soát vai trò và chống ghi trùng

### 10.1. Phân tách trách nhiệm

| Vai trò trong bài thử | Trách nhiệm |
|---|---|
| Người lập đối chiếu | Thu thập hai bên, chốt phạm vi, nhận diện nguyên nhân |
| Kế toán TM02 | Lập điều chỉnh và phương án xử lý ngày nhận |
| Người duyệt của TM02 | Kiểm tra điều kiện kỳ, chứng từ, số tiền và quyền đối tác |
| Người kiểm tra báo cáo tập đoàn | Xác nhận số liệu sau cập nhật và phạm vi loại trừ |
| Người theo dõi kỳ sau | Kiểm chứng hàng vào kho, khoản tạm được xử lý đúng một lần |

Không để người lập tự thay thời điểm chuyển quyền để hợp thức hóa số đã ghi. Nếu bằng chứng mới mâu thuẫn với điều kiện IC-08, phải ghi nhận mâu thuẫn và xin xử lý trong bài thử, không tự bẻ dữ kiện.

### 10.2. Nhận diện duy nhất cho chuỗi điều chỉnh

Khóa kiểm soát nên đủ để truy một điều chỉnh theo giao dịch, đơn vị, kỳ và mục đích. Không dùng riêng số tiền 2.000.000 làm khóa: nhiều giao dịch có thể trùng giá trị.

Khi yêu cầu hoặc tệp được gửi lại:

- Truy trạng thái điều chỉnh IC-08 đã tồn tại hay chưa.
- Trả về tham chiếu đã xử lý thay vì tạo bút toán thứ hai.
- Với hoàn nhập, xác nhận khoản gốc chưa được hoàn nhập bởi tác vụ tự động.
- Với cập nhật báo cáo, phân biệt lấy lại dữ liệu với nạp bổ sung; không để lần chạy sau cộng thêm cùng một adjustment.

Các tên khóa kiểm soát trong bài chỉ diễn giải thiết kế nghiệp vụ, không khẳng định SAP tự chống trùng mọi tình huống nếu chưa cấu hình hoặc kiểm thử.

### 10.3. Gói bằng chứng nghiệm thu

Một gói bằng chứng đủ dùng cho IC-08 gồm:

- Điều kiện chuyển quyền kiểm soát và xác nhận bàn giao ngày 30/06.
- AR của TM01, có IC-08 và đối tác TM02.
- Bản tháng 6 trước điều chỉnh của TM02.
- Phê duyệt và chứng từ bổ sung 2.000.000 tại TM02.
- Bản đối chiếu tháng 6 sau cập nhật, có bộ lọc và thời điểm dữ liệu.
- Kế hoạch hoặc cấu hình hoàn nhập, không chỉ một câu “sẽ xử lý”.
- Chứng từ nhận 10 HH-IC ngày 01/07 và kết quả sổ/kho sau nhận.
- Kết quả AP ròng 2.000.000, hàng đang chuyển 0 và tồn kho 10 chiếc.
- Bằng chứng trước/sau loại trừ nếu phạm vi thực hành có bước hợp nhất.

Không đưa tài khoản ngân hàng, dữ liệu người thật hoặc thông tin thanh toán không cần thiết vào bộ dữ liệu học tập.

## 11. Bài thực hành

Phần này chỉ nêu đề và yêu cầu đầu ra. Tự làm trước khi đọc mục 12.

### Bài A — Dựng đối chiếu tháng 6

Dùng đúng dữ kiện IC-08 ở mục 2.

1. Tính giá trị giao dịch.
2. Lập bảng AR của TM01, AP của TM02 và chênh lệch trước điều chỉnh.
3. Ghi điều chỉnh được duyệt tại TM02 bằng tên tài khoản diễn giải.
4. Lập lại bảng sau điều chỉnh.
5. Ghi số lượng thực sự đã tới kho TM02 tại mốc khóa tháng 6.
6. Nêu các trường cần lưu để người khác tái tạo cùng kết quả.

Đầu ra: một bảng trước/sau, một mô hình bút toán và danh sách bằng chứng. Không tự thêm thuế, tỷ giá hoặc một giao dịch thanh toán.

### Bài B — Truy sang ngày nhận 01/07

Bản thử giả định luồng nhận chính thức sẽ tự ghi khoản phải trả nội bộ.

1. Lập chuỗi hoàn nhập khoản tạm và ghi nhận chính thức.
2. Tính AP sau cùng.
3. Tính giá trị hàng đang chuyển và hàng tại kho sau nhận.
4. Giải thích vì sao không được áp dụng đồng thời cả hai luồng của mục 7.
5. Nếu một yêu cầu hoàn nhập được gửi lại, nêu cách kiểm tra trước khi tác động lần hai.

Đầu ra: bảng biến động AP và tài sản, cùng các tham chiếu cần giữ. Không tự tạo mã tài khoản SAP hoặc số chứng từ được coi là đã phát sinh thật.

### Bài C — Xử lý bốn kết quả tưởng như mâu thuẫn

Giải thích từng trường hợp và đề xuất bước kiểm tra tiếp theo:

| Trường hợp thử | Quan sát |
|---|---|
| C1 | Sổ TM02 đã có điều chỉnh nhưng báo cáo đối chiếu vẫn hiện AP 0 |
| C2 | Tổng AR và AP cùng 2.000.000 nhưng AP gán cho một đối tác không phải TM01 |
| C3 | Báo cáo tháng 6 có AR 2.000.000, còn báo cáo lũy kế đến tháng 7 của bên mua có AP 2.000.000 |
| C4 | Sau nhận, AP của TM02 là 4.000.000 và hàng đang chuyển vẫn còn 2.000.000 |

Đầu ra: nguyên nhân cần kiểm tra, bằng chứng, hướng xử lý; không “sửa” bằng việc nâng dung sai hoặc bỏ bộ lọc kỳ.

### Bài D — Phân biệt khớp và loại trừ

1. Sau điều chỉnh tháng 6, ghi số dư công nợ ở sổ đơn vị.
2. Mô tả tác động của loại trừ AR/AP lên báo cáo hợp nhất.
3. Xác định hàng đang chuyển có bị xóa theo phép loại trừ công nợ hay không.
4. Nêu dữ kiện còn thiếu để tính lợi nhuận nội bộ chưa thực hiện trong hàng tồn.

Đầu ra: một bảng ba tầng gồm sổ TM01, sổ TM02 và báo cáo hợp nhất; ghi rõ hạn chế dữ liệu.

## 12. Tự đối chiếu kết quả

### Đáp án A

```text
Giá trị IC-08             = 10 × 200.000 = 2.000.000 đồng
Trước: AR − AP           = 2.000.000 − 0 = 2.000.000 đồng
Bổ sung tháng 6 tại TM02  = Nợ hàng đang chuyển/Có AP nội bộ 2.000.000
Sau: AR − AP             = 2.000.000 − 2.000.000 = 0
Hàng ở kho TM02 30/06     = 0 chiếc
Hàng đang chuyển         = 10 chiếc, giá trị 2.000.000 đồng
```

Điểm quan trọng không chỉ là số 0, mà là số 0 được tạo bởi đúng điều chỉnh, đúng kỳ và đúng đối tác. Nếu đổi báo cáo sang tháng 7 để có AP, chưa đạt yêu cầu tháng 6.

### Đáp án B

AP cuối phải bằng 2.000.000, không phải 4.000.000:

```text
2.000.000 đầu kỳ − 2.000.000 hoàn nhập + 2.000.000 chính thức = 2.000.000
```

Hàng đang chuyển cuối bằng 0; hàng tại kho là 10 HH-IC, giá trị 2.000.000. Tổng tài sản của lô không tăng thành 4.000.000 do việc chuyển trạng thái.

Nếu luồng có GR/IR hoặc chứng từ trung gian, phải kiểm tra toàn bộ chuỗi và tài khoản đối chiếu thực tế, không chỉ tìm một dòng AP có số mong muốn. Gửi lại yêu cầu hoàn nhập phải truy reversal đã có; không hoàn nhập lại khoản gốc.

### Đáp án C

- **C1:** kiểm tra thời điểm dữ liệu, lần matching/cập nhật, bộ lọc và tầng số liệu. Chưa kết luận điều chỉnh nguồn bị mất; không ghi thêm điều chỉnh chỉ vì ảnh báo cáo cũ chưa thay.
- **C2:** tổng có vẻ khớp nhưng cặp đối tác không khớp. Truy ánh xạ và partner của chứng từ; không chấp nhận bù với công nợ đơn vị khác.
- **C3:** phạm vi khác nhau. AP tháng 7 là bằng chứng diễn biến kỳ sau, không làm AP tháng 6 tự xuất hiện.
- **C4:** dấu hiệu luồng chính thức đã ghi thêm mà khoản tạm chưa được xử lý. Truy chuỗi trước khi sửa; cần đưa AP về một khoản ròng 2.000.000 và hàng đang chuyển về 0, có phê duyệt và liên kết chứng từ.

### Đáp án D

| Tầng kiểm tra | Kết quả hoặc giới hạn |
|---|---|
| Sổ TM01 sau điều chỉnh của TM02 | AR nội bộ vẫn 2.000.000 |
| Sổ TM02 cuối tháng 6 | AP nội bộ 2.000.000 và hàng đang chuyển 2.000.000 |
| Báo cáo hợp nhất sau loại trừ AR/AP | Phần AR/AP nội bộ của IC-08 được loại theo rule đã kiểm tra |
| Hàng đang chuyển | Không bị xóa bởi riêng phép loại trừ AR/AP |
| Lãi nội bộ trong tồn | Chưa tính được vì thiếu giá vốn/biên lãi và dữ kiện phục vụ phép loại trừ tương ứng |

Không đưa số AR/AP sau loại trừ quay lại cập nhật sổ đơn vị như một giao dịch thanh toán.

## 13. Bộ kiểm thử âm và tiêu chí hoàn tất

Mỗi nhánh thử bên dưới phải khôi phục trạng thái nền IC-08 trước khi chạy. Không cộng các lỗi giả lập vào cùng một bộ số rồi so với đáp án chuẩn.

| Nhánh thử | Hành vi cần kiểm tra | Kết quả cần có |
|---|---|---|
| Gửi lại điều chỉnh tháng 6 | Cùng IC-08 và cùng mục đích bổ sung | Không tạo thêm AP hay hàng đang chuyển |
| Gán sai partner | AP tồn tại nhưng không thuộc cặp TM02–TM01 | Báo sai cặp, không coi tổng tiền bằng nhau là đạt |
| Trộn kỳ | Lấy AR tháng 6 so AP tháng 7 | Bị đánh dấu phạm vi không tương đương |
| Lấy dữ liệu trước cập nhật | Báo cáo chưa nhận điều chỉnh | Giữ chênh lệch có giải thích, cập nhật lại đúng luồng; không ghi thêm bút toán |
| Gửi lại yêu cầu hoàn nhập | Khoản tạm đã có reversal | Không giảm AP thêm lần nữa |
| Bỏ hoàn nhập trong luồng tự tạo AP | Nhận chính thức vẫn ghi thêm phải trả | Phát hiện AP trùng và hàng đang chuyển treo; không duyệt hoàn tất |
| Dùng báo cáo rỗng | Hai phía bị lọc ra ngoài | Không chấp nhận số 0 vì thiếu giao dịch IC-08 |
| Nhầm đơn vị tiền | Bên mua hiển thị nghìn đồng | Chuẩn hóa đơn vị trước so, không hạch toán bù |
| Nhầm loại trừ với thanh toán | Muốn xóa AP nguồn sau elimination | Từ chối; giữ riêng sổ đơn vị và tầng hợp nhất |
| Tự đặt tỷ lệ lãi | Muốn tính lãi nội bộ khi chưa có giá vốn | Ghi thiếu dữ liệu, không tạo số giả |

Chỉ đánh dấu bài thử nghiệp vụ hoàn tất khi có thể trả lời “có” cho tất cả các câu dưới đây:

- Đã dùng cùng năm/kỳ, phạm vi số liệu và loại tiền cho hai bên?
- Đã truy đúng IC-08, HH-IC và cặp TM01–TM02?
- Đã lưu bằng chứng chuyển quyền ngày 30/06 theo điều kiện của bài?
- Đã xác minh trước điều chỉnh lệch 2.000.000 và sau điều chỉnh lệch 0?
- Đã ghi rõ hàng chưa tới kho TM02 tại thời điểm khóa tháng 6?
- Đã theo dõi chứng từ ngày 01/07 để kết thúc hàng đang chuyển?
- Đã bảo đảm AP cuối chỉ còn một khoản ròng 2.000.000?
- Đã phân biệt rõ số nguồn, số điều chỉnh báo cáo và số sau loại trừ?
- Đã giữ lịch sử phê duyệt, hoàn nhập và gửi lại, thay vì chỉ lưu ảnh tổng tiền?
- Đã ghi rõ chưa đủ dữ kiện tính lãi nội bộ chưa thực hiện?

Đạt checklist về thiết kế chưa có nghĩa quy trình đã chạy trên SAP. Khi người học có môi trường thử, cần lưu phiên bản, cấu hình, chứng từ và kết quả quan sát; phần chỉ đọc tài liệu phải được tách khỏi phần đã thực hiện.

## 14. Tài liệu tham khảo và điểm cần đọc tiếp

Các nguồn dưới đây là tài liệu chính thức SAP để kiểm tra chức năng và thuật ngữ; dữ kiện và số kiểm soát IC-08 đến từ tình huống giả lập của bài. Tài liệu tham chiếu gồm trang SAP S/4HANA Group Reporting, một số trang chọn phiên bản 2025.002; đối chiếu lại bản triển khai trước khi áp dụng các bước giao diện.

- [Reconciliation Balances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/68f41968f351435eb416acfecf8c4aa5.html?locale=en-US&state=PRODUCTION&version=2025.002): phạm vi số liệu và thước đo tiền khi xem chênh lệch.
- [Group Financial Close](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/4bd4e6f16fde424cac273a8ffd4ce3e6.html?locale=en-us): vị trí của matching, điều chỉnh, phê duyệt và elimination trong khóa sổ tập đoàn.
- [Manage Reconciliation Close](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/26167a064a84434589dd9e997a2204e7.html?locale=en-US&state=PRODUCTION&version=2025.002): giải trình và đóng đối chiếu kỳ, phân biệt số tại lúc đóng với số mới.
- [Post Group Journal Entries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/1fbaf68fd4d148398d5f78fe699f530e.html): thuộc tính và phạm vi của group journal.
- [Reclassification-Based Interunit Elimination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/5eef55b0da37467287c52bf0ac1e8a0a.html?locale=en-US&state=PRODUCTION&version=2025.002): phân biệt loại trừ số dư nội bộ và loại trừ lợi nhuận nội bộ trong hàng tồn.

Điểm ghi nhớ: **xác định đúng kỳ và nguyên nhân trước; điều chỉnh có phê duyệt; truy tiếp sang kỳ nhận hàng; chỉ sau đó mới đánh giá kết quả hợp nhất. Số 0 không có đường đi chứng từ chưa phải là một kết quả đối chiếu đáng tin.**
