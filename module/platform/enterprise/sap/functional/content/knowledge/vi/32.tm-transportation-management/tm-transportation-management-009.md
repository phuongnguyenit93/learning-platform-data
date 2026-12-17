# Tính lại cước theo khối lượng thực giao và xác định phụ phí chỉ tính một lần mỗi chuyến

## 1. Mục tiêu và phạm vi bài học

Một freight order có tổng cước đúng chưa đủ để kết luận quy tắc tính đúng. Người kiểm thử phải chỉ ra được số kg nào làm căn cứ, số tiền nào được tính ở cấp chuyến, dữ liệu lấy từ đâu và tại sao việc nhận lại chứng từ không tạo thêm phụ phí.

Bài này thuộc quản lý vận tải SAP TM, tập trung vào kiểm chứng cước mua dịch vụ vận tải đầu ra. Sau khi học, bạn có thể:

- Lập bảng cước độc lập cho từng chuyến từ chứng từ thực giao.
- Phân biệt khối lượng kế hoạch, khối lượng thực giao và khối lượng tính cước.
- Giải thích ảnh hưởng của nguồn dữ liệu và cấp tính cước trong cấu hình.
- Khoanh vùng phụ phí bị lặp dù tổng kg vẫn đúng.
- Tính lại khi dữ liệu thay đổi mà không cộng chồng kết quả mới lên kết quả cũ.
- Lưu bằng chứng để đối chiếu TM, delivery, kho và chứng từ quyết toán.

Đây là tình huống giả lập TM-08 của công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam. Không thực hiện giao dịch trên hệ thống SAP thật trong bài. Các tên trường, charge type và bảng minh họa dưới đây là cách tổ chức kiểm thử, không phải bộ mã cấu hình SAP bắt buộc.

## 2. Ba đại lượng dễ bị đánh đồng

### 2.1. Khối lượng kế hoạch

Đây là lượng dự kiến khi lập vận tải. Nó có thể xuất phát từ đơn bán, delivery, freight unit hoặc dữ liệu vận tải đã được lập kế hoạch, tùy mô hình tích hợp.

Ví dụ, một nhu cầu ban đầu là 25 chiếc, mỗi chiếc 1 kg. Kế hoạch thể hiện 25 kg. Khi kho mới lấy được 23 chiếc, không thể kết luận đã giao 25 kg chỉ vì freight order vẫn giữ kế hoạch cũ.

### 2.2. Khối lượng thực giao

Đây là lượng thực sự thuộc lần vận chuyển đang được kiểm chứng, có bằng chứng giao dịch phù hợp. Cần ghi rõ quy tắc chọn chứng từ và thời điểm chốt.

Trong ca chính, DL-81 giao 50 chiếc và DL-82 giao 25 chiếc. Mỗi chiếc nặng 1 kg, nên khối lượng thực giao tương ứng là 50 kg và 25 kg.

Một thông điệp xác nhận 25 chiếc được gửi lại không có nghĩa chuyến thứ hai chở thêm 25 chiếc. Nó vẫn là cùng một sự kiện nghiệp vụ nếu khóa tham chiếu không thay đổi.

### 2.3. Khối lượng tính cước

Đây là đại lượng mà quy tắc giá thực sự sử dụng. Trong nhiều hợp đồng, nó có thể khác khối lượng cân thực tế vì có trọng lượng quy đổi, mức tối thiểu hoặc quy tắc khác.

**Riêng bài TM-08**, biểu cước dùng kg thực giao; không có trọng lượng quy đổi, mức sàn, thuế, chiết khấu hay chênh lệch tỷ giá. Vì thế khối lượng tính cước phải bằng khối lượng thực giao đã xác minh.

Không biến giả định này thành kết luận rằng mọi hợp đồng SAP TM đều tính theo khối lượng thực giao. SAP có các thiết lập về nguồn dữ liệu và calculation profile; cần kiểm tra cấu hình của hệ thống thử, không suy từ tên một cột hiển thị. [SAP Help: Calculation Profiles](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/c22354830f944e37883f6e42059325be.html)

## 3. Dữ kiện cần dùng của TM-08

### 3.1. Hàng hóa và chuyến vận chuyển

SO-08 bán chịu 75 chiếc HH-08 cho KH-08. Mỗi chiếc nặng 1 kg. Xe chở tối đa 50 kg.

| Chuyến | Delivery | Ngày xuất thực | Số thực giao | Khối lượng tính theo đề |
|---|---|---|---:|---:|
| FO-81 | DL-81 | 10/06/2026 | 50 chiếc | 50 kg |
| FO-82 | DL-82 | 11/06/2026 | 25 chiếc | 25 kg |

FO-82 được dời lịch nhận một ngày theo phê duyệt của khách. Hai chuyến là hai đối tượng kiểm chứng riêng, không phải một chuyến 75 kg.

Khi xác nhận DL-82, máy quét gửi lại cùng tác vụ lấy 25 chiếc. Không được trừ kho lần nữa và cũng không được tạo thêm một lượng vận chuyển hay một phụ phí.

Phiếu xuất DL-82 từ kho thuê ngoài đến ERP ngày 12/06, trước sự kiện khách trả hàng. Ngày xuất thực vẫn là 11/06. Phải dùng khóa DL-82 để nối về FO-82, không tạo chuyến mới chỉ vì phiếu đến muộn.

### 3.2. Biểu cước mua dịch vụ vận tải đầu ra

Mỗi chuyến có:

- Phần cố định: 200.000 đồng.
- Phần theo khối lượng: 8.000 đồng cho mỗi kg thực giao.
- Phụ phí: 50.000 đồng, đúng một lần cho mỗi chuyến.

VC-02 yêu cầu 1.150.000 đồng do lặp một phụ phí. Theo dữ kiện đề, chỉ chấp nhận 1.100.000 đồng sau điều chỉnh và chưa thanh toán.

### 3.3. Những dữ kiện không được trộn vào cước chuyến

Ngày 15/06 có hóa đơn cước mua vào IN-08 của VC-01, trị giá 1.000.000 đồng cho lô mua 100 chiếc. Đây là cước nhập hàng, không phải cước giao khách của FO-81 và FO-82.

Ngày 12/06, khách trả 5 chiếc theo RT-08. Sự kiện này làm lượng bán thuần giảm, nhưng không xóa lịch sử FO-82 đã giao 25 chiếc. Đề không quy định hoàn cước hoặc cước vận tải ngược cho lần trả hàng, nên không tự thêm hoặc trừ khoản đó.

## 4. Lập công thức trước khi xem kết quả hệ thống

Đặt:

- `q(f)`: kg thực giao duy nhất, đã xác minh của chuyến `f`.
- `B`: phần cố định 200.000 đồng/chuyến.
- `R`: đơn giá 8.000 đồng/kg.
- `S`: phụ phí 50.000 đồng/chuyến.

Với mỗi chuyến thực hiện thuộc ca chính:

```text
Cước trước phụ phí(f) = B + R × q(f)
Phụ phí hợp lệ(f)      = S × 1
Tổng cước(f)           = B + R × q(f) + S
```

Số `1` ở dòng phụ phí là số lần dịch vụ phụ phí được áp dụng cho **một chuyến**, không phải số dòng hàng, số kiện, số thông điệp hay số lần bấm tính lại.

Đơn vị phải khớp:

```text
đồng/chuyến + (đồng/kg × kg) + đồng/chuyến = đồng/chuyến
```

Trong dữ liệu bảng, cần gắn rõ khoản tiền cố định với một chuyến cụ thể. Không cộng trực tiếp các đại lượng “đồng/chuyến” khi chưa xác định số chuyến.

### 4.1. Công thức kiểm soát toàn bộ ca

Nếu tập chuyến hợp lệ là FO-81 và FO-82:

```text
Tổng cước = 2 × 200.000
          + 8.000 × (50 + 25)
          + 2 × 50.000
```

Cách viết này là phép đối chiếu tổng. Nó không thay thế việc kiểm tra từng FO, vì sai lệch của hai chuyến có thể bù trừ cho nhau.

Nếu một chuyến bị thiếu 50.000 và chuyến kia bị thừa 50.000, tổng có thể vẫn đúng trong khi phân bổ theo chứng từ sai.

## 5. Phụ phí “một lần mỗi chuyến” phải được hiểu ở đúng cấp

### 5.1. Không phải một lần cho cả đơn bán

SO-08 có hai lần giao trên hai chuyến. Nếu chỉ tính phụ phí một lần cho cả SO-08 thì thiếu một khoản 50.000 đồng theo biểu cước đã cho.

### 5.2. Không phải một lần cho mỗi delivery item

Một FO có thể chứa nhiều dòng hàng hoặc liên kết nhiều đối tượng nguồn. Số dòng kỹ thuật không tự quyết định số lần phụ phí.

Ví dụ kiểm thử độc lập: giữ nguyên chuyến FO-82, tổng lượng 25 kg và cùng một dịch vụ phụ phí, nhưng thể hiện bằng hai dòng 15 kg và 10 kg. Phụ phí của chuyến vẫn là một khoản 50.000 đồng. Đây chỉ là biến thể biểu diễn của dữ liệu, không phải ca chính có thêm hai chuyến.

### 5.3. Không phải một lần cho mỗi kiện hàng

Trong ca chính, kiện HU và vị trí kho phục vụ truy xuất vật lý. Chúng không phải đơn vị áp dụng phụ phí của biểu cước này.

Việc chuyển một lượng hàng từ một kiện sang hai kiện không làm xuất hiện thêm chuyến. Ngược lại, hai FO khác nhau không được gộp thành một khoản phụ phí chỉ vì cùng lô L8 hoặc cùng khách.

### 5.4. Không phải một lần cho mỗi lần nhận sự kiện

Thông điệp kho gửi lại, lần lưu freight order hay lần chạy lại tính cước đều không phải dịch vụ phụ phí mới.

Bài kiểm thử cần đếm **khoản phụ phí có hiệu lực** theo chuyến. Hệ thống có thể lưu nhiều phiên bản lịch sử để phục vụ audit. Nhiều bản ghi lịch sử không đồng nghĩa được thanh toán nhiều lần.

Trong SAP TM, calculation level và resolution base là các khái niệm ảnh hưởng cách tạo và xác định dòng cước. Không thể bảo đảm quy tắc một-lần bằng cách chỉ đặt tên charge type là “per trip”. Cần kiểm tra cấp và nguồn dữ liệu thực tế đã cấu hình. [SAP Help: Calculation Logic](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/aa9d4772f920498582858e5762cc4a98.html)

## 6. Chuẩn bị phép thử trên hệ thống SAP TM

### 6.1. Ghi nhận phiên bản và phạm vi

Trước khi mô tả thao tác, người thực hiện cần điền:

| Mục | Bằng chứng cần ghi |
|---|---|
| Sản phẩm và phiên bản | Bản SAP TM hoặc SAP S/4HANA được dùng trong môi trường thử |
| Giao diện | Ứng dụng hoặc màn hình thực tế truy cập được |
| Phạm vi tích hợp | Nguồn delivery, kho và cách cập nhật thực hiện vận tải |
| Đối tác/tổ chức | Đúng nhà vận tải, tổ chức mua và tiền tệ của dữ liệu thử |
| Agreement | Bản thỏa thuận và hiệu lực được chọn |
| Profile | Cấp tính cước, nguồn dữ liệu và tùy chọn liên quan |
| Dữ liệu tính giá | Calculation sheet, rate table và đơn vị tính được sử dụng |
| Trạng thái chứng từ | Kế hoạch, thực hiện, tính cước, quyết toán và xử lý hóa đơn |

Không dùng một đường dẫn menu cố định như cam kết áp dụng cho mọi bản triển khai. Nếu chưa có hệ thống chạy được, hoàn thành bảng thiết kế và bảng số học, đánh dấu phần thao tác là **chưa thực hiện**.

### 6.2. Kiểm tra nguồn khối lượng, không chỉ nhãn “actual”

Đối với từng FO, cần trả lời được:

1. Con số kế hoạch đến từ chứng từ nào?
2. Bằng chứng nào xác nhận số thực giao?
3. Số thực tế được cập nhật ở đâu trong chuỗi tích hợp?
4. Charge calculation đang đọc đại lượng nào?
5. Có đổi đơn vị, trọng lượng quy đổi hoặc dữ liệu tổng hợp không?
6. Dòng cước theo kg có hiển thị hoặc truy vết được cơ sở 50 kg/25 kg không?

Nếu một trường thực tế đã cập nhật nhưng charge calculation vẫn dùng lượng kế hoạch, kết quả không thể được duyệt chỉ dựa trên việc trường đó “đã có dữ liệu”.

SAP có tài liệu hỗ trợ công khai mô tả đúng dạng triệu chứng dùng planned quantity thay actual quantity. Phần preview không cung cấp toàn bộ cách xử lý; cần xem đây là lý do kiểm tra nguồn dữ liệu theo phiên bản, không là bằng chứng một giải pháp cấu hình cụ thể đã được áp dụng. [SAP KBA 3488046](https://userapps.support.sap.com/sap/support/knowledge/en/3488046)

### 6.3. Mô hình dòng cước minh họa

Bài dùng ba loại khoản tiền có ý nghĩa độc lập:

| Nhóm minh họa | Cơ sở | Giá trị đơn vị | Phạm vi kiểm soát |
|---|---|---:|---|
| Cố định chuyến | Một chuyến hợp lệ | 200.000 đồng | Không lặp vì có thêm dòng hàng |
| Theo kg | Khối lượng thực giao | 8.000 đồng/kg | Không nhân lại tổng kg ở mỗi dòng |
| Phụ phí chuyến | Một dịch vụ phụ phí/chuyến theo đề | 50.000 đồng | Một khoản hiệu lực trên mỗi FO |

Không cần tự tạo mã chuẩn giả định cho SAP. Trong môi trường thử, ghi lại mã charge type thật được dùng và ánh xạ nó vào ý nghĩa ở bảng trên.

Cũng không được xóa một dòng cước chỉ vì có cùng số tiền với dòng khác. Hai chuyến khác nhau đều có phụ phí 50.000 là hợp lệ. Khóa kiểm soát phải bao gồm đối tượng nghiệp vụ, không chỉ số tiền.

## 7. Quy trình tính lại có kiểm soát

### Bước 1: Chụp trạng thái trước thay đổi

Lưu phiên bản cước hiện tại, khối lượng làm cơ sở và các dòng có hiệu lực. Chỉ rõ đây là kết quả kế hoạch hay kết quả cần duyệt theo thực giao.

Nếu chưa có dữ kiện về lượng kế hoạch khác, không tự nói ca chính “giảm từ 30 xuống 25 kg”. Ca chính chỉ cho biết lượng thực giao là 50 và 25 kg.

### Bước 2: Nối bằng chứng thực giao về đúng chuyến

Chuỗi tham chiếu tối thiểu:

```text
SO-08
  ├─ DL-81 ─ FO-81 ─ 50 chiếc × 1 kg
  └─ DL-82 ─ FO-82 ─ 25 chiếc × 1 kg
```

Lưu khóa delivery, ngày xuất thực, trạng thái giao dịch và nguồn xác nhận. Đối với DL-82, tách ngày 11/06 thực hiện khỏi ngày 12/06 ERP nhận phiếu.

Một phiếu đến muộn được gắn về FO-82 đang có; nó không tạo FO thứ ba.

### Bước 3: Xác minh điều kiện tính giá

Đối chiếu agreement, hiệu lực, đơn vị VND/kg, cấp tính cước và nguồn đại lượng. Ca mẫu không có điều khoản phạt giao trễ hoặc phụ phí do thay ngày nhận.

FO-82 trễ 20 phút theo lịch hẹn mới không làm phát sinh thêm một khoản tiền nếu đề không quy định điều đó.

### Bước 4: Tính lại trên đối tượng được phép

Thực hiện thao tác tính cước theo quyền và giao diện của môi trường thử. Ghi lại kết quả, thông báo và thời điểm thao tác.

SAP mô tả quy trình standard charge calculation sử dụng dữ liệu thỏa thuận và dữ liệu charge management; chi tiết và thông báo có thể được xem trên vùng Charges của chứng từ liên quan. Bài kiểm thử cần lưu được cơ sở giá và dòng kết quả, không chỉ ảnh tổng tiền. [SAP Help: Standard Charge Calculation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/257f0399a7a14795ac3f993ac2a22430.html)

### Bước 5: So phiên bản trước và sau

Kết quả mới là trạng thái cước hiệu lực sau tính lại, không phải khoản phải cộng thêm vào toàn bộ tổng cũ.

Lập bảng:

| Khóa | Trước | Sau | Giải thích bắt buộc |
|---|---:|---:|---|
| Khối lượng tính cước | Ghi số quan sát | Ghi số quan sát | Chứng từ nào làm cơ sở |
| Phần cố định | Ghi số quan sát | Ghi số quan sát | Cùng hay khác chuyến |
| Phần theo kg | Ghi số quan sát | Ghi số quan sát | Biến động kg × đơn giá |
| Phụ phí hiệu lực | Ghi số quan sát | Ghi số quan sát | Số lần hợp lệ theo FO |
| Tổng hiệu lực | Ghi số quan sát | Ghi số quan sát | Không cộng lặp phiên bản |

Nếu hệ thống có cơ chế khóa hoặc giữ cước đã chốt, cần xử lý theo quy trình kiểm soát thay đổi của môi trường thử. Không tự giả định bấm Calculate Charges sẽ ghi đè mọi dòng thủ công hoặc điều chỉnh chứng từ đã hạch toán.

### Bước 6: Nhận lại cùng sự kiện và tính lại lần nữa

Gửi lại bản sao sự kiện đã dùng trong môi trường kiểm thử, giữ nguyên tham chiếu nghiệp vụ. Xác minh:

- Không tăng số delivery hoặc số FO.
- Không tăng khối lượng thực giao.
- Không có thêm phụ phí hiệu lực.
- Tổng cước hiệu lực không đổi khi dữ liệu nghiệp vụ không đổi.
- Lịch sử kỹ thuật vẫn cho phép nhận biết lần tiếp nhận lại.

Đây là phép kiểm tra tính lặp an toàn, không phải yêu cầu xóa lịch sử.

### Bước 7: Khớp với yêu cầu của nhà vận tải

Đối chiếu từng chuyến và từng nhóm khoản tiền trước khi quyết toán. Nếu yêu cầu có 1.150.000 đồng, không phân bổ đều phần chênh lệch 50.000 vào hai chuyến để làm cho bảng “cân”.

Cần truy ra phụ phí thứ ba nằm ở chứng từ nào. Dữ kiện chỉ cho biết có một phụ phí bị lặp, không chỉ rõ nó thuộc FO-81 hay FO-82. Phải đọc bằng chứng của hệ thống thử để xác định, không tự gán.

### Bước 8: Chặn lan truyền sai lệch xuống bước tài chính

Chỉ chấp nhận giá trị đã điều chỉnh đúng theo đề. Ghi rõ 1.100.000 đồng là cước giao khách của VC-02, hạch toán riêng vào chi phí bán hàng và chưa chi.

Freight settlement và invoice verification là bước sau có kiểm soát riêng. Một bảng tính cước đúng không chứng minh đã tạo hoặc hạch toán chứng từ tài chính thành công.

## 8. Đề thực hành

Hãy tự làm phần này trước khi mở phần đối chiếu.

### Bài A: Lập bảng cước ca chính

Dùng dữ kiện ở mục 3, điền bảng:

| Chuyến | Kg thực giao | Cố định | Theo kg | Trước phụ phí | Phụ phí hợp lệ | Tổng |
|---|---:|---:|---:|---:|---:|---:|
| FO-81 | 50 | ? | ? | ? | ? | ? |
| FO-82 | 25 | ? | ? | ? | ? | ? |
| Tổng | ? | ? | ? | ? | ? | ? |

Giải thích vì sao xe có tải tối đa 50 kg không làm phần theo kg của FO-82 tự tăng lên tương ứng 50 kg.

### Bài B: Điều tra yêu cầu 1.150.000 đồng

Một bảng đối chiếu cho thấy:

- Số chuyến hợp lệ vẫn là hai.
- Tổng khối lượng tính cước là 75 kg.
- Phần cố định và phần theo kg không sai.
- Yêu cầu nhà vận tải cao hơn tổng được phép.

Hãy xác định loại sai lệch, giá trị sai lệch và bằng chứng cần bổ sung để biết nó thuộc chuyến nào. Không tự chọn chuyến bị lỗi khi dữ liệu chưa cho biết.

### Bài C: Phiếu kho đến muộn và máy quét gửi lại

DL-82 xuất thực ngày 11/06; ERP nhận phiếu ngày 12/06. Máy quét đã gửi lại cùng tác vụ lấy 25 chiếc.

Hãy nêu các khóa liên kết và số kiểm soát cần giữ nguyên. Có được tạo thêm FO, ghi thêm 25 kg hoặc thêm một phụ phí vì ngày nhận phiếu thay đổi không?

### Bài D: Khách trả hàng sau giao

Khách trả 5 chiếc từ DL-82 theo RT-08. Tồn cuối ca là 30 chiếc; lượng bán thuần là 70 chiếc.

Một người đề xuất tính lại cước FO-82 theo 20 kg vì “khách chỉ giữ 20”. Hãy chỉ ra giả định bị thay đổi và điều khoản còn thiếu nếu muốn điều chỉnh cước thật sự.

### Bài E: Biến thể thiếu hàng trước xuất

Đặt lại dữ liệu của phép thử riêng. Yêu cầu lấy 25 chiếc nhưng kho chỉ lấy được 23; còn 2 chiếc mở.

1. Tại thời điểm này đã đủ bằng chứng rằng chuyến thực giao 23 kg chưa?
2. Nếu sau đó có bằng chứng hợp lệ xác nhận một chuyến thực giao đúng 23 kg, biểu cước bài học cho tổng bao nhiêu?
3. Hai chiếc còn mở có được cộng vào cước của chuyến đã giao không?
4. Nếu sau này giao tiếp, cần thêm dữ kiện nào để xác định phần cố định và phụ phí?

### Bài F: Biến thể khách giảm lượng trước xuất

Đặt lại dữ liệu của phép thử riêng. Kho đã lấy 25 chiếc nhưng khách giảm xuống 20 trước xuất; phải trả 5 về A02.

Nếu chứng từ cuối cùng xác nhận một chuyến chỉ thực giao 20 chiếc, hãy tính cước theo biểu mẫu. Đối chiếu với trường hợp RT-08 ở bài D và giải thích vì sao không thể dùng chung cách xử lý.

### Bài G: Phép thử biểu diễn và chạy lại

Giữ nguyên một chuyến 25 kg:

- Lần thử 1 có một dòng 25 kg.
- Lần thử 2 có hai dòng 15 kg và 10 kg, không tạo chuyến hoặc dịch vụ phụ phí mới.
- Lần thử 3 nhận lại cùng thông điệp của lần 2.
- Lần thử 4 chạy tính lại khi dữ liệu không đổi.

Hãy ghi kết quả cước hiệu lực mong đợi và cách phân biệt dòng lịch sử với dòng sẽ được quyết toán.

## 9. Tự đối chiếu và giải thích

### 9.1. Bảng ca chính

| Chuyến | Kg | Cố định | Theo kg | Trước phụ phí | Phụ phí | Tổng |
|---|---:|---:|---:|---:|---:|---:|
| FO-81 | 50 | 200.000 | 400.000 | 600.000 | 50.000 | 650.000 |
| FO-82 | 25 | 200.000 | 200.000 | 400.000 | 50.000 | 450.000 |
| Tổng | 75 | 400.000 | 600.000 | 1.000.000 | 100.000 | 1.100.000 |

Số kiểm soát:

```text
FO-81: 200.000 + 50 × 8.000 + 50.000 = 650.000
FO-82: 200.000 + 25 × 8.000 + 50.000 = 450.000

Tổng: 650.000 + 450.000 = 1.100.000 đồng
```

Tải tối đa 50 kg là ràng buộc khả năng chở của xe, không phải cam kết thanh toán tối thiểu 50 kg/chuyến. Biểu cước đề bài không có điều khoản đó.

Cước trước phụ phí của hai chuyến cộng lại là 1.000.000 đồng. Số tiền này tình cờ bằng hóa đơn cước mua vào IN-08 nhưng không phải cùng một nghiệp vụ.

### 9.2. Phụ phí bị lặp

```text
Yêu cầu của VC-02                  = 1.150.000
Giá trị được phép                  = 1.100.000
Chênh lệch cần loại khỏi yêu cầu   =    50.000 đồng
```

Hai chuyến hợp lệ phải có hai khoản phụ phí hiệu lực, tổng 100.000 đồng. Nếu có ba khoản 50.000, tổng phụ phí là 150.000 đồng và bị thừa một khoản.

Không đủ thông tin để nói phụ phí bị lặp ở FO-81 hay FO-82. Cần tra dòng yêu cầu, tham chiếu FO, loại phí, nguồn phát sinh và lịch sử thay đổi.

Nếu nhà vận tải đã yêu cầu 1.150.000 nhưng chưa được chấp nhận, việc bác 50.000 là điều chỉnh yêu cầu sai, không tự động là một bút toán giảm công nợ đã hạch toán. Nếu chứng từ đã đi xa hơn trong một biến thể thử khác, phải ghi rõ trạng thái và quy trình điều chỉnh riêng.

### 9.3. Phiếu đến muộn và thông điệp trùng

Ca chính vẫn có:

- Hai chuyến FO-81 và FO-82.
- Tổng lượng giao ra 75 chiếc, tương ứng 75 kg.
- Hai khoản phụ phí hợp lệ.
- Cước hiệu lực 1.100.000 đồng.

DL-82 vẫn tham chiếu cùng FO-82 và ngày xuất thực 11/06. Thời điểm nhận vào ERP không tạo quyền thu thêm phí.

Các khóa minh họa phục vụ kiểm soát có thể gồm mã nguồn, delivery, chuyến, loại sự kiện và định danh giao dịch gốc. Đây là thiết kế bằng chứng của bài, không phải khẳng định một khóa kỹ thuật chuẩn áp dụng cho mọi connector SAP.

### 9.4. Trả hàng sau giao khác giảm lượng trước xuất

RT-08 xảy ra sau khi FO-82 đã giao 25 chiếc. Bảng lượng bán thuần 70 chiếc phục vụ đối chiếu thương mại và kho. Nó không thay thế 75 kg vận chuyển đầu ra đã thực hiện trong ca chính.

Muốn thay đổi cước sau giao phải có điều khoản và bằng chứng về quyền hoàn cước hoặc điều chỉnh dịch vụ. Đề không cung cấp điều đó. Vì vậy giữ FO-82 ở 25 kg, không tự tính 20 kg.

Cũng không tự thêm chi phí xe nhận hàng trả. Thông tin về chuyến vận tải ngược, nhà vận tải và giá chưa có.

### 9.5. Biến thể thiếu hàng

Chỉ “đã lấy 23 chiếc” chưa chứng minh khách đã nhận hoặc chuyến đã thực giao 23 kg theo quy tắc bằng chứng đã chọn.

Nếu phép thử có xác nhận cuối cùng rằng một chuyến thực giao 23 kg:

```text
200.000 + 23 × 8.000 + 50.000 = 434.000 đồng
```

Hai chiếc còn mở không được tính như đã giao. Nếu sau này giao tiếp, phải xác định chúng đi trong chuyến mới hay bổ sung vào một đối tượng vận tải hiện có, dịch vụ nào đã thực hiện và hợp đồng áp dụng ra sao. Không tự tính phí một chuyến mới khi đề chưa xác nhận có chuyến đó.

### 9.6. Biến thể giảm lượng trước xuất

Với một chuyến thực giao đúng 20 kg:

```text
200.000 + 20 × 8.000 + 50.000 = 410.000 đồng
```

So với chuyến 25 kg, chênh lệch là 40.000 đồng, bằng 5 × 8.000. Phần cố định và phụ phí không đổi vì vẫn một chuyến, cùng một dịch vụ phụ phí theo điều kiện của biến thể.

Khác biệt quyết định là 5 chiếc đã được rút khỏi lần giao trước xuất. Trong RT-08, chúng đã đi trên chuyến 25 kg rồi mới được trả lại.

### 9.7. Biến thể dòng hàng và tính lại

Các lần thử một dòng 25 kg hoặc hai dòng 15 + 10 kg đều phải cho cước hiệu lực 450.000 đồng nếu không đổi dịch vụ.

Nhận lại sự kiện và tính lại không làm tổng thành 900.000 đồng. Có thể có lịch sử tính toán, nhưng trạng thái được chấp nhận vẫn chỉ là cước hiệu lực của cùng chuyến.

Nếu phụ phí bị nhân đôi khi tách dòng, hãy kiểm tra cấp áp dụng và nguồn phân rã dòng cước. Nếu lượng theo kg bị nhân đôi, hãy kiểm tra nguồn tổng hợp và cách ánh xạ lượng, thay vì chỉ sửa tổng tiền bằng tay.

## 10. Ma trận kiểm thử tối thiểu

| Mã kiểm thử | Đầu vào/thao tác | Kỳ vọng | Dấu hiệu không đạt |
|---|---|---|---|
| C01 | FO-81 giao 50 kg | 650.000 | Dùng tải hoặc lượng khác |
| C02 | FO-82 giao 25 kg | 450.000 | Tính theo tải xe 50 kg |
| C03 | Tổng hai FO | 1.100.000 | Chỉ một phụ phí cho cả SO |
| C04 | Thêm dòng phụ phí lặp trong yêu cầu | Bác phần thừa 50.000 | Chấp nhận 1.150.000 |
| C05 | Gửi lại tác vụ DL-82 | Không thêm lượng/FO/phụ phí | Tăng tổng sau nhận lại |
| C06 | DL-82 đến ERP muộn | Khớp FO-82, giữ ngày xuất thực | Tạo chuyến mới theo ngày nhận |
| C07 | RT-08 sau giao | Không tự giảm cước FO-82 | Dùng lượng bán thuần làm kg giao |
| C08 | Một FO 25 kg biểu diễn 15 + 10 | Giữ tổng 450.000 | Cố định hoặc phụ phí nhân đôi |
| C09 | Tính lại không đổi dữ liệu | Tổng hiệu lực không đổi | Cộng chồng bản cước mới |
| C10 | Xác nhận riêng một chuyến 23 kg | 434.000 | Cộng hai chiếc còn mở |
| C11 | Xác nhận riêng một chuyến 20 kg | 410.000 | Trộn với RT-08 ca chính |
| C12 | Chỉ có picking 23, chưa có thực giao | Chưa đủ bằng chứng duyệt cước thực giao | Tự coi picking là hoàn tất giao |

Mỗi biến thể C08, C10 và C11 phải được đặt lại dữ liệu độc lập. Không cộng 434.000 hay 410.000 vào tổng 1.100.000 của ca chính.

## 11. Hồ sơ bằng chứng và tiêu chí nghiệm thu

Một hồ sơ đủ dùng cần có:

1. Bảng nguồn chứng từ theo FO, delivery, ngày xuất thực và lượng duy nhất.
2. Bằng chứng chuyển đổi 1 chiếc = 1 kg trong phạm vi bài.
3. Thỏa thuận giá được chọn, hiệu lực và đơn vị.
4. Chi tiết cước trước và sau tính lại, gồm cơ sở kg và cấp áp dụng phí.
5. Bằng chứng xác định phụ phí hiệu lực một lần trên từng FO.
6. Log tiếp nhận lại DL-82 và kết quả cước không đổi.
7. Bảng yêu cầu VC-02, sai lệch 50.000 và kết quả điều chỉnh.
8. Trạng thái bước tài chính, không đồng nhất “tính đúng” với “đã trả tiền”.
9. Ghi rõ phép nào chỉ thiết kế, phép nào đã thực hiện trong hệ thống thử.

Mẫu ghi nhận:

```text
Chuyến:
Delivery:
Ngày xuất thực / ngày ERP nhận:
Khối lượng thực giao / đơn vị:
Bằng chứng nguồn:
Agreement và hiệu lực:
Profile / cấp tính / nguồn dữ liệu:
Cước cố định:
Cước theo kg:
Phụ phí hiệu lực / số lần:
Tổng trước và sau:
Thông điệp nhận lại:
Kết quả đối chiếu yêu cầu:
Trạng thái quyết toán / thanh toán:
Người kiểm tra / thời điểm / kết luận:
```

Chấp nhận ca chính khi từng chuyến đúng, tổng đúng, phụ phí không lặp và toàn bộ kết quả truy về được chứng từ nguồn. Không chấp nhận chỉ vì tổng sau một sửa tay bằng 1.100.000 đồng mà không giải thích được cấu phần.

## 12. Liên hệ đối chiếu kho và tài chính theo giả định đề

Các số sau là điểm kiểm soát của tình huống, không phải hướng dẫn hạch toán chung cho mọi triển khai:

- Giao ra 75 chiếc, nhận trả 5, bán thuần 70, tồn cuối 30 chiếc.
- Cước giao khách VC-02 đúng 1.100.000 đồng, thuộc chi phí bán hàng và chưa thanh toán.
- Cước mua VC-01 là 1.000.000 đồng, phân bổ cho 100 chiếc của lô mua theo giả định riêng.
- Không đưa thêm 1.100.000 vào giá nhập, giá vốn hoặc tồn kho của ca chính.
- Lãi gộp mẫu 3.500.000; sau cước bán còn 2.400.000 đồng.

Nếu một báo cáo còn 2.350.000 sau cước bán, chênh lệch 50.000 là dấu hiệu phù hợp với lỗi phụ phí lặp. Đó mới là hướng điều tra, chưa đủ để kết luận nguyên nhân nếu chưa truy chứng từ.

## 13. Ghi nhớ

**Khối lượng thực giao quyết định phần biến đổi; chuyến thực sự quyết định số lần phần cố định và phụ phí trong biểu mẫu này.**

Giữ riêng ba câu hỏi khi kiểm chứng:

1. Hàng nào đã thực sự đi trên chuyến?
2. Quy tắc giá đang đọc dữ liệu nào và áp dụng ở cấp nào?
3. Khoản tiền nào có hiệu lực để đi tiếp, thay vì chỉ tồn tại trong lịch sử?

Tính lại đúng là xác định lại kết quả hiệu lực từ dữ kiện được phép, không phải tính thêm một chuyến hay thêm một phụ phí mỗi lần nhận thông điệp.
