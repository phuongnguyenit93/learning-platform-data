# Kiểm tra thứ tự phụ thuộc khi chuyển cấu hình giữa các môi trường

Một nhóm cấu hình có thể hoạt động ở development nhưng chưa hoạt động ở test nếu các phần phụ thuộc chưa đến đủ hoặc được triển khai sai thứ tự. Đưa quan hệ sang trước khi có đối tượng được tham chiếu, chuyển một quy tắc trước phần mở rộng mà nó sử dụng hoặc bỏ bước chuẩn bị dữ liệu chủ đều có thể làm giao dịch dừng ở đích.

SAP functional cần kiểm tra **phụ thuộc giữa đối tượng, trạng thái của từng phần tại đích và thứ tự để đạt một trạng thái nghiệp vụ nhất quán**. Thứ tự không chỉ là danh sách số transport request. Nó còn gồm dữ liệu chủ, hoạt động tại đích, tích hợp và các điểm kiểm chứng liên phân hệ.

Bài học dùng ví dụ mở một plant để thực hiện mua nhập kho và giao hàng. Các mã request và dữ liệu là giả định học tập, không phải yêu cầu thực hiện transport trên một hệ thống cụ thể. Công cụ cùng cơ chế triển khai phải được xác nhận theo edition, phiên bản và landscape của dự án.

## 1. Phân biệt ba loại thứ tự

| Loại thứ tự | Câu hỏi | Ví dụ |
|---|---|---|
| Thứ tự phụ thuộc logic | Đối tượng nào cần có trước để phần sau có ý nghĩa? | Có plant trước khi xác nhận quan hệ plant–company code |
| Thứ tự công cụ cho phép/yêu cầu | Hệ thống quản lý export/import theo cơ chế nào? | Có loại request bắt buộc theo thứ tự, có phụ thuộc cần giải quyết trước release |
| Thứ tự sẵn sàng nghiệp vụ | Khi nào có đủ điều kiện cho người dùng chạy giao dịch? | Cấu hình xong, dữ liệu vật tư/đối tác đủ, quyền và kết nối đã được chuẩn bị |

Ba loại có liên quan nhưng không trùng hoàn toàn. Một bộ dữ liệu có thể được import về kỹ thuật nhưng chưa đủ cho giao dịch. Ngược lại, một tiền đề có thể đã tồn tại hợp lệ tại đích nên không cần chuyển lại chỉ để giống lịch sử triển khai nguồn.

Mục tiêu là trạng thái đích đúng và có thể chứng minh. Không sao chép máy móc thứ tự ngày tạo request nếu thứ tự đó không phản ánh quan hệ thực tế.

## 2. Phụ thuộc có thể nằm ngoài cấu hình

| Nhóm phụ thuộc | Ví dụ | Bằng chứng cần có |
|---|---|---|
| Định nghĩa → tham chiếu | Mã tổ chức trước quan hệ gán | Đối tượng và khóa tại đích |
| Đối tượng kỹ thuật → cấu hình sử dụng | Trường hoặc thành phần mở rộng trước quy tắc tham chiếu | Phiên bản đối tượng cùng trạng thái triển khai |
| Cấu hình → dữ liệu chủ | Phạm vi tổ chức/danh mục cần có trước khi mở rộng dữ liệu | Nạp/tạo dữ liệu thành công và đọc lại |
| Dữ liệu chủ → giao dịch | Vật tư, đối tác và giá đủ trước đơn mua | Ca dữ liệu đầu vào |
| Cấu hình/dữ liệu → tích hợp | Mã plant mới được hệ thống ngoài nhận diện | Ánh xạ và thông điệp kiểm chứng |
| Nghiệp vụ → bước kích hoạt | Chỉ cho dùng khi toàn bộ chuỗi sẵn sàng | Tiêu chí kiểm tra trước sử dụng |

Không đưa mọi đối tượng vào transport request như thể đó là cùng một cơ chế. Dữ liệu chủ có thể cần công cụ phân phối/migration hoặc bước tạo riêng. Kết nối, tài khoản kỹ thuật hoặc một số thiết lập tại đích cũng có thể cần quy trình riêng, tùy loại đối tượng và landscape.

Cần ghi rõ phụ thuộc nào công cụ tự kiểm, phụ thuộc nào do nhóm triển khai phải kiểm soát. Không xem kết quả dependency check trống là bằng chứng không còn phụ thuộc nghiệp vụ.

## 3. Bắt đầu từ thay đổi cuối cùng người dùng cần

Ví dụ yêu cầu:

> Plant P200 thuộc C100 phải mua và nhận vật tư VT01 vào S001, sau đó phục vụ giao hàng trong phạm vi bán S100/10 với shipping point SP20.

Từ câu này, tách các kết quả:

- Đơn mua sử dụng đúng purchasing organization phục vụ P200.
- Nhận hàng tạo lượng tại P200/S001 và giá trị tại C100 theo thiết kế.
- Hóa đơn mua ghi đúng công nợ và đối chiếu nhận–hóa đơn.
- Đơn bán dùng được P200 trong distribution chain được phép.
- Shipping point xác định đúng và delivery xử lý đúng phạm vi.
- Các hệ thống kho/tích hợp có liên quan nhận đúng mã mới.

Sau đó mới xác định các đối tượng cấu hình, dữ liệu và gói triển khai cần thiết. Không dùng tên request “Mở plant” làm bản mô tả phạm vi duy nhất.

## 4. Xây dựng danh mục và bản đồ phụ thuộc

### 4.1. Mẫu một dòng danh mục

```text
Mã mục triển khai:
Đối tượng/activity và khóa đầy đủ:
Môi trường/client hoặc phạm vi sử dụng:
Trạng thái hiện có tại đích:
Giá trị mục tiêu:
Request/gói/phiên bản chứa thay đổi:
Tiền đề bắt buộc và lý do:
Cơ chế triển khai:
Người thực hiện, người kiểm chứng:
Bằng chứng hoàn tất:
Ca nghiệp vụ phụ thuộc:
```

Cột trạng thái đích cần các giá trị như chưa có, có nhưng khác, đã đúng hoặc chưa xác nhận. Đừng coi “có mã” tương đương đã đúng phiên bản/thuộc tính.

### 4.2. Dùng đồ thị thay cho một chuỗi giả định

Quy ước mũi tên A → B nghĩa là **B cần A đáp ứng trước khi hoàn tất/sử dụng theo loại phụ thuộc được ghi**.

```mermaid
flowchart LR
    B[Đường cơ sở C100 và điều kiện kế toán] --> P[Định nghĩa P200]
    P --> A[Assignment và storage location]
    S[Định nghĩa SP20 và dữ liệu danh mục] --> SH[Assignment và xác định shipping]
    A --> SH
    A --> MD[Dữ liệu vật tư và đối tác theo phạm vi]
    F[Thiết lập định giá và tài khoản liên quan] --> MD
    MD --> PT[Ca mua - nhận - hóa đơn]
    MD --> ST[Ca bán - giao - hóa đơn]
    SH --> ST
    W[Ánh xạ kho hoặc tích hợp nếu có] --> ST
```

Đồ thị này minh họa, không ấn định mọi hệ thống kiểm các tiền đề ở cùng thời điểm. Mỗi cạnh cần lý do: kiểm tra tham chiếu khi import, điều kiện khi tạo dữ liệu hay điều kiện khi chạy giao dịch.

Một số nhánh có thể thực hiện độc lập sau khi đủ tiền đề. Không bắt mọi nhóm chờ nhau nếu không có quan hệ; nhưng những bước cùng thay đổi một đối tượng hoặc có thể xung đột phải được điều phối.

### 4.3. Phát hiện vòng phụ thuộc

Nếu A cần B và B cần A, kiểm tra:

- Có đang mô tả quá rộng, gộp nhiều thành phần vào một mục không?
- Có thể tách phần định nghĩa trước và phần liên kết sau không?
- Có cần một đơn vị triển khai nhất quán hoặc cơ chế giải quyết phụ thuộc do công cụ hỗ trợ không?
- Có phụ thuộc chỉ cần trước giao dịch, không cần trước import không?

Không phá vòng bằng cách bỏ kiểm tra, thêm giá trị giả hoặc import cưỡng bức mà chưa hiểu hậu quả.

## 5. Ánh xạ phụ thuộc vào request và các bước ngoài request

Giả sử môi trường bài có C100 và các nền tảng kế toán chung đã hợp lệ. Phần bổ sung được tổ chức như sau:

| Mục | Nội dung minh họa | Tiền đề/trạng thái cần xác nhận |
|---|---|---|
| R01 | Định nghĩa plant P200 và shipping point SP20 cùng thuộc tính thuộc phạm vi | Đường cơ sở cần có tại đích |
| R02 | P200 → C100; P200/S001; O200 phục vụ P200 theo mô hình đã chốt | Định nghĩa tổ chức liên quan đã có |
| R03 | Phần định giá/xác định tài khoản và tham số nghiệp vụ cần bổ sung cho ca | Đúng phạm vi và tài khoản/danh mục được tham chiếu |
| R04 | S100/10 → P200; SP20–P200; quy tắc shipping cần thiết | Định nghĩa, quan hệ nền và danh mục đầu vào |
| D01 | Mở rộng VT01 và BP dùng mua/bán theo phạm vi mới | Cấu hình tổ chức cùng các điều kiện dữ liệu chủ đã sẵn sàng |
| L01 | Bước tại đích/tích hợp nếu cần | Danh sách hoạt động được xác nhận theo môi trường |
| T01 | Kiểm thử mua–nhận–hóa đơn | R02/R03/D01 và điều kiện giao dịch |
| T02 | Kiểm thử bán–giao–hóa đơn | R04/D01/L01 và nguồn tồn phù hợp |

Tên R01–R04 là nhãn học tập. Đối tượng thực tế có thể nằm trong các gói khác và không nhất thiết gom đúng như bảng. Functional phải đọc nội dung, khóa và phiên bản chứ không chỉ tên gói.

D01 không mặc định có trong R01–R04. L01 cũng không phải chỗ gom mọi việc chưa rõ; phải liệt kê từng bước, người phụ trách và bằng chứng.

## 6. Kiểm tra nội dung trước release/export

Đối với từng gói:

1. Mở danh sách task/object và khóa được ghi nhận bằng công cụ phù hợp.
2. So với danh mục thay đổi: đủ đối tượng mục tiêu, không có phần ngoài phạm vi không được giải thích.
3. Xác nhận tiền đề đã có tại đích hoặc nằm trong gói sẽ đi trước/cùng đơn vị triển khai.
4. Kiểm tra object/khóa chồng lấn với gói khác.
5. Xác nhận phiên bản nội dung cùng người sở hữu và kết quả kiểm thử nguồn.
6. Ghi phụ thuộc ngoài gói và cơ chế thực hiện.

Không suy mỗi lần bấm Save tạo một đơn vị triển khai độc lập hoàn chỉnh. Nội dung được export phụ thuộc loại object, khóa và cơ chế của công cụ. Cần xem trạng thái/nội dung thực tế tại thời điểm thích hợp.

### Chồng lấn cùng khóa

Giả sử R10 chứa giá trị A cho cùng khóa mà R11 sau đó đổi thành B. Nếu đích cần B, việc đưa lại nội dung cũ sau nội dung mới có thể làm giá trị quay về A, tùy object và cơ chế triển khai.

Do đó, phải xác định:

- Hai gói có thực sự chứa cùng đối tượng/khóa không.
- Phiên bản nào là mục tiêu cuối và đã được kiểm thử.
- Thứ tự và nội dung export/import thực tế sẽ áp dụng gì.
- Có thay đổi hợp lệ khác cần giữ không.

Không giải quyết bằng cách “luôn import lại request mới nhất” mà bỏ kiểm tra các phụ thuộc hoặc thay đổi chồng lấn khác.

## 7. Dùng kiểm tra phụ thuộc của công cụ, hiểu giới hạn

### 7.1. CTS/Transport Organizer khi môi trường áp dụng

Công cụ quản lý transport cung cấp nội dung request, trạng thái và log. Người phụ trách transport phối hợp xác nhận route, client/hệ thống đích và lịch import. Functional cung cấp ý nghĩa phụ thuộc, khóa cùng ca nghiệp vụ cần kiểm.

Không tự giả định số request tăng dần là thứ tự logic, hoặc ngày release là ngày thay đổi nghiệp vụ có hiệu lực. Đọc kế hoạch và trạng thái thực tế.

### 7.2. Public Edition và các ứng dụng quản lý cấu hình

SAP mô tả dependency check trong Export Customizing Transports/Managing Customizing Requests. Documentation cũng nêu giới hạn loại phụ thuộc được hiển thị trong phần Dependencies; một số loại mở rộng không nằm trong cùng danh sách đó. [Nguồn: SAP Help — Managing Customizing Requests](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/9118b7038be14ed78967138c1c2b445a.html).

Vì vậy:

- Chạy và đọc kết quả theo khả năng được môi trường cung cấp.
- Đối chiếu thêm software collection hoặc cơ chế mở rộng liên quan nếu có.
- Giữ danh mục phụ thuộc nghiệp vụ/dữ liệu ngoài kết quả tự động.
- Không tự dùng giải pháp merge/move giữa mọi loại request; công cụ có giới hạn theo loại và trạng thái.

SAP có hướng dẫn về các trường hợp phụ thuộc giữa request, nội dung mở rộng và thứ tự bắt buộc của CBC transports. Phương án xử lý phải theo đúng tình huống và phiên bản; không bỏ một request tiền nhiệm chỉ vì có nội dung không muốn dùng. [Nguồn: SAP KBA 3547695 — Export Customizing Transports FAQ](https://userapps.support.sap.com/sap/support/knowledge/en/3547695).

### 7.3. Kết quả kiểm tra không thay thế thử nghiệp vụ

Một công cụ có thể phát hiện tham chiếu thiếu nhưng không biết VT01 dùng sai đơn vị thương mại, giá nhập hay điều kiện thanh toán theo yêu cầu doanh nghiệp. Functional vẫn cần kiểm dữ liệu và kịch bản.

Nếu kiểm tra tự động dừng vì phụ thuộc, đọc đối tượng và lý do trước khi thay cấu hình hoặc gộp gói. Không dùng một thay đổi nghiệp vụ không được yêu cầu để làm kết quả kiểm tra chuyển xanh.

## 8. Chuẩn bị kế hoạch triển khai có điểm kiểm tra

Một kế hoạch đủ cụ thể nên nêu điều kiện bắt đầu và điều kiện hoàn tất, không chỉ giờ dự kiến.

| Chặng | Điều kiện bắt đầu | Thực hiện | Điểm kiểm tra |
|---|---|---|---|
| 0 — xác nhận đường cơ sở | Đúng môi trường và bản phát hành | Đọc dữ liệu/cấu hình nền | Không có khoảng trống chưa được xử lý |
| 1 — định nghĩa và nền | Gói cần thiết sẵn sàng | Triển khai R01 và phần nền liên quan | Object cùng khóa tồn tại đúng tại đích |
| 2 — quan hệ/quy tắc | Tiền đề chặng 1 đã đạt | Triển khai R02–R04 theo quan hệ thực tế | Đọc lại quan hệ và quy tắc mục tiêu |
| 3 — dữ liệu/bước tại đích | Cấu hình cần cho dữ liệu đã đạt | D01 và L01 theo danh mục | Dữ liệu đủ, ánh xạ và trạng thái đúng |
| 4 — kiểm chứng | Điều kiện giao dịch đủ | Chạy T01/T02 | Chứng từ, lượng, giá trị và phạm vi đúng |
| 5 — bàn giao sử dụng | Ca và điểm còn mở được kết luận | Cập nhật trạng thái cùng hướng dẫn | Biết phạm vi nào đã sẵn sàng |

Các mục R02–R04 không có nghĩa phải luôn thực hiện theo số trong mọi dự án. Danh sách thứ tự cuối cần dựa trên đồ thị, loại công cụ và trạng thái đích.

Một ca kiểm thử có thể cần dữ liệu tạo sau triển khai; phải chốt ai tạo và có tác động gì. Không coi “đợi người dùng tự tạo” là một bằng chứng sẵn sàng.

## 9. Đọc log kỹ thuật và xác nhận trạng thái sau import

### 9.1. Không chỉ nhìn màu tổng

Với transport log thuộc bối cảnh ABAP được tài liệu SAP mô tả, các return code thường gồm 0 thành công, 4 cảnh báo, 8 lỗi một số đối tượng và 12 trở lên là lỗi nghiêm trọng/gián đoạn theo chương trình. Phải đọc log chi tiết cùng loại công cụ. [Nguồn: SAP Help — Return Codes in the Transport Log](https://help.sap.com/docs/ABAP_PLATFORM_NEW/c238d694b825421f940829321ffa326a/71ba2f1c922146d2b0b41371d1fa632c.html).

| Quan sát | Cách xử lý về mặt xác nhận |
|---|---|
| Không có lỗi kỹ thuật theo log | Tiếp tục đọc lại object và kiểm nghiệp vụ |
| Có cảnh báo | Xác định object/thông điệp, ảnh hưởng và cách kết luận; không bỏ qua vì chưa đỏ |
| Có đối tượng lỗi | Khoanh phần đã vào/phần chưa vào và các bước sau bị ảnh hưởng |
| Import bị gián đoạn hoặc lỗi công cụ | Người phụ trách kỹ thuật xử lý; functional cung cấp phạm vi cần kiểm lại |

Return code không phải chứng nhận rằng một phương án nghiệp vụ đáp ứng yêu cầu. Số 0 cũng không tự chứng minh đúng client, đúng dữ liệu chủ hoặc không bị gói khác ghi đè sau đó.

### 9.2. Đọc lại trạng thái đích

Với mỗi mục, kiểm khóa và giá trị thực tế tại đúng môi trường/client. Có thể dùng chức năng xem được hỗ trợ, bản xuất hoặc xác nhận của người có quyền.

Ghi thời điểm sau import và các bước cần có hiệu lực. Nếu ứng dụng có cơ chế cache/activation riêng, chỉ xử lý theo điều kiện cùng tài liệu của nó; không xóa cache hoặc khởi động lại ngẫu nhiên như một bước bắt buộc cho mọi cấu hình.

## 10. Tình huống lỗi: quan hệ có nhưng dữ liệu chủ chưa sẵn sàng

Sau R01–R04, QAS có P200/C100, S001, O200 và SP20 đúng thiết kế. Người kiểm thử không tạo được đơn mua VT01 và đề nghị import lại R02.

Bằng chứng đọc lại cho thấy:

- R02 đã có đúng quan hệ và khóa tại QAS/client mục tiêu.
- VT01 chưa có dữ liệu kế toán/định giá cần thiết tại phạm vi P200.
- D01 mới hoàn tất dữ liệu chung và phần mua, chưa hoàn tất phần kế toán cho ca có định giá.

Kết luận: phụ thuộc dữ liệu chủ chưa đủ, chưa có bằng chứng R02 lỗi. Cần hoàn tất đúng phần D01, kiểm lại dữ liệu rồi chạy lại ca mua.

Không sửa loại vật tư hoặc loại nghiệp vụ để tránh kiểm tra định giá. Làm vậy sẽ thay bản chất ca và không còn chứng minh yêu cầu mua nhập kho có giá trị.

### Biến thể lỗi khác

Nếu R04 không thể được sử dụng vì SP20 chưa tồn tại ở đích, cần kiểm R01 và nội dung liên quan. Sau khi sửa tiền đề, xác định có phải import lại phần nào của R04 hoặc xử lý bước sau theo cơ chế công cụ; không mặc định lỗi trước đó tự biến thành thành công khi tiền đề xuất hiện.

Bản triển khai có thể đã áp dụng một phần đối tượng. Trước chạy lại, cần biết trạng thái hiện tại và các gói mới đã vào để tránh ghi đè thay đổi hợp lệ khác.

## 11. Ca kiểm chứng mua hàng sau khi đủ phụ thuộc

### 11.1. Dữ liệu

| Dữ kiện | Giá trị học tập |
|---|---|
| Mã công ty / purchasing organization | C100 / O200 |
| Plant / storage location | P200 / S001 |
| Vật tư / nhà cung cấp | VT01 / NCC01, đã đủ phạm vi |
| Đơn vị / tiền tệ | Chiếc / VND |
| Lượng mua, nhận và hóa đơn | 100 chiếc |
| Giá mua/định giá giả định | 100.000 VND/chiếc |
| Tồn đầu | 0 |

Giả định mua có định giá, giá trị nhận bằng lượng nhân giá; không thuế, phí, ngoại tệ, chênh lệch, trả hàng hoặc nghiệp vụ khác. Các ngày/kỳ, quyền và tài khoản đã phù hợp; chưa thanh toán.

### 11.2. Kỳ vọng

```text
Giá trị nhận/hóa đơn = 100 × 100.000 = 10.000.000 VND.
```

| Sự kiện | Nợ | Có |
|---|---|---|
| Nhận vào P200/S001 | Hàng tồn 10.000.000 | GR/IR 10.000.000 |
| Ghi sổ hóa đơn NCC01/C100 | GR/IR 10.000.000 | Phải trả 10.000.000 |

Sau hóa đơn: tồn 100 chiếc trị giá 10.000.000 VND; GR/IR của chuỗi bằng không; phải trả chưa thanh toán Có 10.000.000 VND tại C100.

Giữ số đơn/dòng, chứng từ nhận, hóa đơn và journal entry liên quan. Kiểm đúng company code cùng tổ chức, không chỉ số tiền. Tên tài khoản là chức năng minh họa; số hiệu phải lấy theo thiết kế.

Ca này chứng minh một phần luồng mục tiêu đã sẵn sàng. Nó chưa kiểm R04 hoặc hệ thống kho ngoài nếu chúng chỉ được dùng khi bán/giao.

## 12. Ca bán hàng tiếp nối để kiểm nhánh shipping

Dùng tồn 100 chiếc của phần 11 trong cùng chuỗi, không tạo thêm một bộ tồn đầu. Bán 30 chiếc, giá 150.000 VND/chiếc, giữ giá vốn giả định 100.000 VND/chiếc và các giả định giản lược. Chưa thu tiền.

Kiểm:

- Sales organization/distribution channel S100/10 hợp lệ với P200 trong quy trình đã chọn.
- Dòng đơn dùng đúng P200 và dữ liệu xác định shipping point cho ra SP20.
- Delivery có tham chiếu đúng, trạng thái kho và goods issue được xác nhận.
- Nếu có WMS/EWM trong L01, sự kiện và phản hồi khớp giữa các hệ thống.
- Hóa đơn đã ghi nhận kế toán tại company code của ca.

Kỳ vọng:

```text
Giá vốn = 30 × 100.000 = 3.000.000 VND.
Doanh thu/phải thu = 30 × 150.000 = 4.500.000 VND.
Tồn còn = 100 - 30 = 70 chiếc.
Giá trị tồn còn = 7.000.000 VND.
```

| Sự kiện | Nợ | Có |
|---|---|---|
| Xuất bán 30 | Giá vốn 3.000.000 | Hàng tồn 3.000.000 |
| Hóa đơn bán | Phải thu 4.500.000 | Doanh thu 4.500.000 |

Có delivery chưa chứng minh goods issue đã hoàn tất. Có số hóa đơn chưa chứng minh journal entry đã tạo. Đây là những điểm kiểm tra nghiệp vụ sau triển khai, tách với trạng thái import.

Không cố dùng SP20 cho một plant khác chỉ để chứng minh “mã đã chuyển”. Ca phải kiểm đúng quan hệ và dữ liệu đã thiết kế.

## 13. Hồi quy, ảnh hưởng chồng lấn và kiểm tra tại môi trường kế tiếp

Sau khi nhánh mới đạt, chọn ca hồi quy có căn cứ:

| Thay đổi | Ca hồi quy nên xem xét |
|---|---|
| Bổ sung P200 | Một plant hiện hữu có dùng phần cấu hình chung bị thay không |
| Đổi quy tắc shipping cho một tổ hợp | Tổ hợp lân cận phải giữ hành vi cũ |
| Thêm danh mục hoặc tài khoản dùng chung | Quy trình đang dùng cùng mã/phạm vi được tham chiếu |
| Triển khai mở rộng được cấu hình mới gọi đến | Cả luồng mới và luồng hiện hữu đi qua phần mở rộng |
| Sửa gói bị import thiếu | Ca từng bị chặn và các phần đã vào có thể chịu ảnh hưởng khi chạy lại |

Không lặp mọi ca vô hạn. Chọn dựa trên thay đổi, phụ thuộc và sai lệch còn mở; khi bằng chứng đủ, tiếp tục hoàn tất bàn giao.

Khi chuyển từ QAS sang môi trường tiếp theo, không coi các tiền đề đều giống QAS. Đọc lại đường cơ sở, dữ liệu tham chiếu và các bước tại đích. Một gói chạy đúng ở QAS vẫn có thể gặp vấn đề nếu production có khóa/danh mục hoặc phiên bản khác.

## 14. Phương án khôi phục không phải đảo thứ tự import

Nếu triển khai không đạt, không mặc định import các request theo thứ tự ngược sẽ hoàn nguyên. Transport có thể thay hoặc xóa dữ liệu theo nội dung; giao dịch đã phát sinh cũng không tự được đảo.

Cần phân biệt:

- **Chưa phát sinh giao dịch:** xác định đối tượng đã áp, các gói liên quan và phương án sửa/khôi phục được công cụ hỗ trợ.
- **Đã có dữ liệu chủ mới hoặc cập nhật:** xem các nơi dùng và các lần phân phối đã diễn ra.
- **Đã phát sinh chứng từ/bút toán:** giữ lịch sử và thiết kế xử lý nghiệp vụ phù hợp; đổi cấu hình không tự xóa tồn/công nợ đã ghi nhận.

Trong bài, nếu đã nhận 100 chiếc thì đưa cấu hình về trạng thái cũ không tự trả tồn về 0. Cần quyết định có tiếp tục vận hành, sửa cấu hình, đảo nghiệp vụ hay phương án khác theo trạng thái cùng thẩm quyền của dự án.

Một sửa lỗi tiếp theo thường cần được đưa theo luồng quản lý thay đổi đã chốt, kèm phụ thuộc và kiểm chứng mới. Không sửa trực tiếp đích rồi để nguồn tiếp tục phát hành trạng thái cũ mà không có kế hoạch đồng bộ.

## 15. Mẫu bàn giao thứ tự triển khai

```text
Mục tiêu và phạm vi:
Môi trường/client đích, phiên bản:
Đường cơ sở đã xác nhận:
Danh sách gói/phiên bản cùng object/khóa:
Đồ thị phụ thuộc và lý do từng cạnh:
Thứ tự bắt buộc của công cụ:
Dữ liệu chủ và bước ngoài gói:
Người thực hiện/kiểm chứng từng chặng:
Điều kiện bắt đầu, hoàn tất và dừng:
Log, trạng thái đọc lại và điểm còn mở:
Ca nghiệp vụ, hồi quy cùng số liệu kỳ vọng:
Phương án xử lý nếu triển khai một phần:
Trạng thái sẵn sàng theo từng phạm vi:
```

Nếu cần một quyết định triển khai cuối theo quy trình dự án, hồ sơ phải đủ cụ thể để người quyết định xem được nội dung, thứ tự và bằng chứng. Không yêu cầu chấp thuận một danh sách request chưa biết object hoặc chưa giải quyết dữ liệu phụ thuộc.

Trong công việc đã được giao, việc đọc log, thu bằng chứng, phân tích phụ thuộc và hoàn thiện gói là các bước cần làm để đưa phương án đến trạng thái có thể kiểm tra.

## 16. Bài tập tự đối chiếu

Một dự án có các mục độc lập với tình huống trên:

- X1: định nghĩa plant P300.
- X2: gán P300 → C300 và tạo P300/S001.
- X3: mở rộng VT03 tại P300 với dữ liệu mua/định giá.
- X4: quy tắc mới dùng một thành phần mở rộng E1.
- E1: phiên bản mở rộng cần cho X4, triển khai bằng cơ chế riêng.
- T1: nhận 50 chiếc VT03 vào P300/S001, giá trị giả định 200.000 VND/chiếc.

Giả định C300 cùng các điều kiện nền đã có hợp lệ; tài liệu xác nhận X2 cần X1, X3 cần X2, X4 cần E1. X3 không có trong gói cấu hình X1/X2.

Trả lời trước khi xem đối chiếu:

1. Những quan hệ thứ tự nào đã đủ căn cứ xác định?
2. Có thể xếp toàn bộ theo ngày tạo request mà bỏ E1 không?
3. X1/X2 import thành công nhưng T1 báo thiếu dữ liệu VT03: đã chứng minh transport lỗi chưa?
4. Trạng thái dependency check không liệt kê E1 có cho phép bỏ phụ thuộc đã được tài liệu xác nhận không?
5. Khi T1 hoàn tất theo bộ giả định không thuế/phí/chênh lệch và chưa hóa đơn, lượng/giá trị cùng GR/IR mong đợi là gì?

### Tự đối chiếu

Có các cạnh X1 → X2 → X3 → T1 và E1 → X4. Chưa có dữ kiện khẳng định X4 phải trước hoặc sau X1/X2; cần thêm quan hệ sử dụng nếu muốn kết luận. Không tạo thứ tự bắt buộc giữa các nhánh chỉ vì số hoặc ngày request.

E1 dùng cơ chế riêng nhưng vẫn là tiền đề của X4. Kết quả công cụ không hiển thị không hủy bỏ phụ thuộc đã xác nhận; cần xem giới hạn check và kế hoạch triển khai.

Nếu X1/X2 đúng tại đích nhưng X3 chưa được thực hiện, lỗi T1 có thể do thiếu dữ liệu chủ. Phải kiểm nội dung và điều kiện trước thay vì import lại mù quáng.

```text
Lượng tồn tăng = 50 chiếc.
Giá trị nhận = 50 × 200.000 = 10.000.000 VND.
Nợ hàng tồn = 10.000.000 VND.
Có GR/IR = 10.000.000 VND.
```

Chưa có hóa đơn nên GR/IR Có 10.000.000 VND phù hợp bộ giả định. Không tự tạo hóa đơn để thay một tiêu chí triển khai.

## 17. Tiêu chí xác nhận thứ tự đã được kiểm tra

Mọi đối tượng trong phạm vi có tiền đề, trạng thái đích, cơ chế triển khai và người kiểm chứng rõ. Thứ tự tôn trọng quan hệ logic lẫn ràng buộc công cụ, đồng thời bao gồm dữ liệu và bước ngoài transport.

Sau triển khai, log kỹ thuật cần được đọc cùng trạng thái thực tế và ca nghiệp vụ. Chỉ khi chứng từ, lượng, giá trị, tổ chức và bút toán khớp kỳ vọng trong phạm vi đã nêu, functional mới có cơ sở xác nhận chuỗi phụ thuộc đã được đáp ứng cho quy trình đó.