# Lưu số chứng từ cùng bằng chứng thao tác rồi đảo hoặc dọn dữ liệu theo quy ước đào tạo

## 1. Một bài thực hành hoàn tất cần có dấu vết và trạng thái kết thúc

Trong SAP, việc thấy thông báo thành công chưa đủ để chứng minh bài thực hành đúng. Người học cần lưu tham chiếu kết quả, kiểm tra chứng từ và tác động liên quan, rồi kết thúc dữ liệu theo quy ước của lớp. Có bài giữ nguyên kết quả để làm tiếp; có bài cần đảo một phần nghiệp vụ; có bài chỉ dọn bản nháp hoặc tệp trung gian.

**Lưu bằng chứng và kết thúc dữ liệu** là một phần của quy trình thực hành, không phải việc làm thêm khi hết giờ. Nếu mất số chứng từ, chọn nhầm đối tượng để đảo hoặc xóa mất bằng chứng, người học sẽ khó giải thích số lượng, giá trị và trạng thái của lần chạy.

Trong **SAP_FUNCTIONAL**, các nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics có liên kết với nhau. Vì vậy, cần nối thao tác nguồn với dữ liệu chủ, chứng từ và bút toán giữa các phân hệ. Một thay đổi ở màn hình đầu không tự chứng minh toàn chuỗi đã đúng; một lần đảo cũng không tự chứng minh mọi tác động đã trở về trạng thái mong muốn.

Sau bài này, người học có thể:

- Ghi số chứng từ đúng loại và đủ ngữ cảnh để tra cứu.
- Lưu bằng chứng trước thao tác, sau ghi nhận và sau xử lý kết thúc.
- Phân biệt xem trước, lưu nháp, ghi nhận, đảo và xóa hoặc dọn đối tượng.
- Xác định phụ thuộc trước khi đảo một nghiệp vụ.
- Đối chiếu kết quả ròng và bàn giao trạng thái dữ liệu cho lần học tiếp theo.

## 2. Phân biệt các hành động có vẻ giống nhau trên giao diện

| Hành động | Ý nghĩa cần kiểm tra | Không nên suy ra |
|---|---|---|
| Xem trước hoặc mô phỏng | Cho xem nội dung hay kết quả dự kiến theo chức năng | Chưa đủ chứng minh chứng từ đã được ghi nhận |
| Lưu nháp hoặc trạng thái trung gian | Lưu nội dung để tiếp tục theo thiết kế ứng dụng | Không mặc định đã có tác động tồn kho hoặc kế toán |
| Ghi nhận nghiệp vụ | Hoàn tất sự kiện theo ứng dụng, có thể tạo chứng từ và tác động | Không mặc định mọi hệ thống ngoài đã cập nhật ngay |
| Sửa thông tin được phép | Thay đổi trường hoặc trạng thái trong giới hạn ứng dụng | Không mặc định có thể sửa số lượng hoặc giá trị đã ghi nhận như sửa văn bản |
| Đảo hoặc hủy nghiệp vụ đã ghi nhận | Tạo hoặc thực hiện xử lý ngược phù hợp với nghiệp vụ và hệ thống | Không đồng nghĩa xóa sạch lịch sử hoặc tự khôi phục mọi dữ liệu |
| Xóa bản nháp hoặc dọn tệp | Loại bỏ đối tượng chưa ghi nhận hoặc đầu ra theo quyền và phạm vi | Không xóa tác động của chứng từ đã hạch toán |

Tên nút có thể thay đổi theo ứng dụng và ngôn ngữ. Phải đọc ý nghĩa hành động và trạng thái thực tế, không phân loại chỉ bằng chữ Save hoặc Cancel.

Với chứng từ vật tư, SAP mô tả việc sửa nội dung biến động hoặc số lượng đã ghi nhận bằng cách đảo chứng từ rồi ghi nhận lại, thay vì chỉnh trực tiếp như một bản nháp. [SAP Help — The Document Concept](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/b19bce0a4e5f4256b101ed2be62fa94b.html).

Điều này không có nghĩa mọi trường của mọi chứng từ đều bất biến. Một số thông tin có thể sửa theo quy tắc của ứng dụng. Cần phân biệt trường mô tả với nội dung ảnh hưởng ghi nhận và đối chiếu.

## 3. Lưu số chứng từ đúng loại, đủ khóa và có liên kết

### 3.1. Một nghiệp vụ có thể có nhiều số tham chiếu

Ví dụ, nhận hàng theo đơn mua có thể cần theo dõi:

- Số đơn mua và dòng đơn mua.
- Chứng từ vật tư của lần nhận.
- Chứng từ kế toán liên quan nếu nghiệp vụ có định giá và tạo bút toán.
- Tham chiếu đầu ra hoặc tích hợp nếu nằm trong bài.
- Chứng từ đảo và quan hệ với chứng từ gốc nếu sau đó thực hiện đảo.

Số đơn mua không thay cho số chứng từ nhận hàng. Một đơn mua có thể có nhiều lần nhận hoặc nhiều dòng. Nếu chỉ ghi “đã làm đơn mua X”, không đủ để chọn đúng lần nhận cần kiểm tra hoặc đảo.

### 3.2. Ghi đủ ngữ cảnh khóa

Với từng loại chứng từ, cần lưu các thành phần được ứng dụng dùng để tra cứu, ví dụ số, năm, đơn vị tổ chức và dòng liên quan khi có yêu cầu. Ghi thêm môi trường, client hoặc tenant để tránh tìm đúng số trong sai nơi.

Không mặc định một chuỗi số là duy nhất giữa mọi loại chứng từ, năm, công ty hoặc hệ thống. Không đoán số tiếp theo từ chứng từ của mình hay của bạn học.

### 3.3. Mẫu nhật ký cho một lần chạy

| Thông tin | Nội dung cần ghi |
|---|---|
| Chủ lần chạy | Mã học viên hoặc nhóm |
| Bài và lần chạy | Mã bài, R01 hoặc quy ước tương ứng |
| Môi trường | Hệ thống, client hoặc tenant, phạm vi tổ chức |
| Dữ liệu chủ | Vật tư, đối tác, đối tượng chi phí hoặc dữ liệu liên quan |
| Chứng từ nguồn | Loại, khóa và dòng cần dùng |
| Chứng từ tạo mới | Loại, khóa đầy đủ, ngày và nội dung chính |
| Liên kết phân hệ | Chứng từ kế toán, lệnh hoặc đối tượng liên quan |
| Bằng chứng | Tên tệp hoặc vị trí được lớp sử dụng |
| Trạng thái kết thúc | Giữ lại, đảo xong, dọn nháp hoặc còn việc chưa xử lý |

Một dòng nhật ký nên đủ để người khác mở đúng đối tượng và hiểu vì sao nó thuộc bài của bạn. Mô tả “ảnh số 3” hoặc “chứng từ mới nhất” không ổn định khi phát sinh thêm dữ liệu.

### 3.4. Ghi ngay sau bước ghi nhận

Khi có kết quả, lưu tham chiếu trước khi chuyển bước. Sau đó mở hoặc tra lại chứng từ để xác nhận đúng dữ liệu. Nếu thông báo quá ngắn hoặc chỉ có liên kết, dùng chức năng tra cứu phù hợp để lấy thông tin đầy đủ.

Không bấm ghi nhận thêm lần nữa chỉ vì chưa kịp chụp thông báo. Trước hết, kiểm tra lịch sử và trạng thái để xác định lần trước đã tạo tác động hay chưa.

## 4. Thiết kế bộ bằng chứng theo ba thời điểm

### 4.1. Trước thao tác

Mục đích là chứng minh điều kiện đầu vào và mốc so sánh. Tùy bài, lưu:

- Phạm vi hệ thống và bộ lọc.
- Chứng từ nguồn, dòng và trạng thái.
- Số lượng hoặc giá trị đầu kỳ trong phạm vi bài.
- Các thuộc tính dữ liệu chủ quan trọng.
- Dữ liệu sắp ghi nhận: tham chiếu, số lượng, đơn vị tính, ngày và đối tượng.

Không cần chụp mọi màn hình. Chọn bằng chứng giúp người đọc kiểm tra tiêu chí của bài và giải thích chênh lệch nếu có.

### 4.2. Sau ghi nhận

Cần chứng minh sự kiện thực sự đã hoàn tất ở mức yêu cầu:

- Tham chiếu chứng từ và trạng thái.
- Dòng dữ liệu thực tế được ghi nhận.
- Quan hệ với chứng từ nguồn.
- Số lượng hoặc giá trị sau thao tác.
- Chứng từ kế toán hoặc đối tượng chi phí khi nghiệp vụ có tác động liên quan.

Một ảnh thông báo thành công chỉ chứng minh một phần. Nếu số lượng trên chứng từ sai, thông báo thành công không làm kết quả đó đúng.

### 4.3. Sau đảo hoặc dọn dữ liệu

Bằng chứng kết thúc cần cho thấy:

- Đã xử lý đúng đối tượng của lần chạy.
- Có chứng từ hoặc trạng thái đảo phù hợp và tham chiếu về gốc.
- Số lượng, giá trị hoặc trạng thái ròng đạt mục tiêu kết thúc.
- Các chứng từ và phụ thuộc còn lại được ghi rõ.
- Đầu ra và bằng chứng cần giữ vẫn tra cứu được.

“Đã dọn xong” phải được diễn đạt cụ thể, ví dụ “đã đảo lần xuất và lần nhận của R01; giữ đơn mua để xem lịch sử; không còn bản nháp của bài”. Không dùng cụm này như lời khẳng định rằng môi trường đã trở về y hệt trước buổi học nếu chưa kiểm tra.

## 5. Chất lượng bằng chứng: ít nhưng có thể kiểm tra

### 5.1. Bằng chứng nên thể hiện gì?

Một ảnh hoặc tệp xuất hữu ích cần có đối tượng, ngữ cảnh và kết quả. Nếu cắt quá sát, chỉ còn số tiền mà mất tiền tệ, đơn vị tính hoặc bộ lọc, người khác khó đánh giá.

| Mục tiêu kiểm tra | Bằng chứng phù hợp |
|---|---|
| Đúng chứng từ nguồn | Khóa và dòng nguồn trên chứng từ kết quả |
| Đúng số lượng | Số lượng và đơn vị tính trên dòng thực tế |
| Đúng phạm vi | Công ty, nhà máy, kho hoặc đối tượng tương ứng |
| Đúng giá trị | Số tiền, tiền tệ và cách chọn dữ liệu phù hợp |
| Đúng tác động xuyên phân hệ | Liên kết chứng từ và các dòng kế toán hoặc chi phí liên quan |
| Đã đảo đúng | Chứng từ gốc, chứng từ đảo và kết quả ròng |
| Không ảnh hưởng bạn học | Bộ lọc, mã dữ liệu và tập chứng từ thuộc lần chạy của mình |

### 5.2. Tên tệp và ghi chú

Có thể đặt theo quy ước như:

```text
H017_P2P02_R01_01_before.pdf
H017_P2P02_R01_02_receipt.pdf
H017_P2P02_R01_03_issue.pdf
H017_P2P02_R01_04_reversal.pdf
H017_P2P02_R01_05_final_check.xlsx
```

Đây là tên minh họa, không yêu cầu một định dạng tệp cụ thể. Ghi chú bên trong hoặc nhật ký cần nêu tiêu chí mà tệp chứng minh. Khi chạy lần mới, giữ mã lần chạy riêng để không ghi đè bằng chứng của lần trước.

### 5.3. Phạm vi dữ liệu cần thiết

Dùng dữ liệu và đầu ra thuộc phạm vi bài. Nếu tệp xuất có chứng từ của cả lớp, chỉnh lại bộ lọc hoặc đánh dấu rõ phần liên quan trước khi dùng làm bằng chứng.

Không đưa thông tin truy cập hoặc dữ liệu không phục vụ tiêu chí bài vào ảnh. Phần này nhằm giữ bằng chứng gọn và đúng phạm vi, không thay thế quy định quản lý dữ liệu của môi trường học tập.

## 6. Đọc phụ thuộc trước khi đảo

### 6.1. Đảo từ nghiệp vụ gốc và ứng dụng phù hợp

Khi một nghiệp vụ logistics tạo bút toán kế toán liên quan, cần xác định cách đảo tại quy trình nguồn để giữ nhất quán. Không tự tạo một bút toán đối ứng chỉ vì số dư sẽ về đúng con số, trong khi chứng từ vật tư và lịch sử nghiệp vụ vẫn còn tác động cũ.

SAP mô tả việc đảo biến động hàng hóa có tham chiếu chứng từ vật tư gốc qua giao dịch hoặc ứng dụng được hỗ trợ. Điểm vào cụ thể cần theo hệ thống và phạm vi bài. [SAP Learning — Cancellations, Return Deliveries, and Returns](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/posting-cancellations-return-deliveries-and-returns).

### 6.2. Xem chuỗi chứng từ và trạng thái liên quan

Trước khi đảo, hỏi:

1. Có đúng chứng từ, năm, dòng và lần chạy không?
2. Chứng từ đã được đảo toàn bộ hoặc một phần chưa?
3. Có bước tiếp theo nào đã dùng kết quả đó không?
4. Tồn, kỳ ghi nhận, trạng thái và quyền hiện tại có đáp ứng điều kiện không?
5. Có hệ thống ngoài hoặc đầu ra nào cần được đối chiếu sau xử lý không?
6. Quy ước lớp yêu cầu giữ lại, đảo toàn bộ hay chỉ một phần?

Một trình tự thường dùng trong bài là xử lý các bước sau trước khi xử lý bước trước, nếu chúng có quan hệ phụ thuộc. Đây là định hướng lập kế hoạch, không phải quy tắc đảo cố định cho mọi quy trình SAP.

### 6.3. Một số phụ thuộc tiêu biểu

| Nghiệp vụ muốn xử lý | Phụ thuộc cần kiểm tra |
|---|---|
| Đảo nhận hàng | Tồn và trạng thái liên quan, lần xuất hoặc chuyển sau đó, hóa đơn nếu có, phạm vi kho tích hợp |
| Đảo hóa đơn mua | Trạng thái hóa đơn, quan hệ công nợ và thanh toán, tác động liên quan theo quy trình |
| Xử lý chứng từ đã được thanh toán hoặc bù trừ | Quan hệ clearing, chứng từ thanh toán và lựa chọn xử lý được ứng dụng hỗ trợ |
| Đảo xuất hàng bán | Giao hàng, hóa đơn bán và các bước tiếp theo theo kịch bản |
| Đảo xác nhận sản xuất | Các lần xác nhận, tiêu hao, nhập sản phẩm hoặc trạng thái liên quan |

Không đổi cấu hình dùng chung chỉ để vượt một điều kiện đảo trong bài. Nếu hệ thống từ chối, ghi lại thông báo và dữ kiện, rồi xác định nguyên nhân với người phụ trách lớp.

### 6.4. Reset clearing khác đảo bút toán

Với một số nghiệp vụ kế toán, bỏ liên kết bù trừ và đảo chứng từ là hai xử lý khác nhau. Tài liệu SAP phân biệt lựa chọn reset-only, trong đó các chứng từ gốc còn nguyên và các khoản mục được mở lại, với việc đảo giao dịch gốc khi cần sửa lỗi. [SAP Learning — Performing the Clearing Process](https://learning.sap.com/courses/applying-business-processes-in-accounting-and-financial-close/performing-the-clearing-process_e15cea18-4b57-468e-98ac-17cfffbf8c72).

Do đó, sau một hành động reset, không được suy rằng giá trị gốc đã bị đảo. Cần xác định chính xác mục tiêu bài và trạng thái mong đợi.

## 7. Ví dụ xuyên suốt: lưu bằng chứng rồi đảo nhận và xuất vật tư

### 7.1. Dữ kiện và quy ước kết thúc

Học viên H017 dùng vật tư riêng M-H017. Tồn đầu là 60 đơn vị. Đơn giá dùng trong ví dụ là 75.000 VND/đơn vị và không thay đổi trong toàn bài.

Lần chạy R01 gồm:

1. Nhận 24 đơn vị theo đơn mua riêng.
2. Xuất tiêu dùng 6 đơn vị vào đối tượng chi phí được giao.
3. Lưu bằng chứng và đối chiếu.
4. Theo quy ước đào tạo của tình huống, đảo toàn bộ lần xuất rồi đảo toàn bộ lần nhận; giữ chứng từ và bằng chứng để xem lịch sử.

Giả định nhận có định giá vào tồn, xuất ghi nhận chi phí, không thuế, không phí phụ, không chênh lệch định giá, không có hóa đơn, thanh toán hoặc giao dịch khác. Giả định các điều kiện và quyền đảo phù hợp đã được chuẩn bị. Các mã trong ví dụ chỉ là nhãn học tập; số chứng từ thật do hệ thống và đối tượng tương ứng xác định.

### 7.2. Bảng số lượng và giá trị mong đợi

| Mốc | Tác động số lượng của bước | Tồn sau bước | Tác động giá trị tồn của bước | Giá trị tồn sau bước theo giả định |
|---|---:|---:|---:|---:|
| Ban đầu | 0 | 60 | 0 | 4.500.000 VND |
| Nhận 24 | +24 | 84 | +1.800.000 VND | 6.300.000 VND |
| Xuất 6 | −6 | 78 | −450.000 VND | 5.850.000 VND |
| Đảo xuất 6 | +6 | 84 | +450.000 VND | 6.300.000 VND |
| Đảo nhận 24 | −24 | 60 | −1.800.000 VND | 4.500.000 VND |

Các phép tính chính:

```text
Giá trị nhận = 24 × 75.000 = 1.800.000 VND
Giá trị xuất = 6 × 75.000 = 450.000 VND
Tồn cuối = 60 + 24 − 6 + 6 − 24 = 60 đơn vị
Thay đổi giá trị tồn ròng của R01 = 0 VND
Ảnh hưởng chi phí ròng của lần xuất và đảo xuất = 0 VND
```

Số dư cuối trở về mức đầu theo các giả định. Tuy nhiên, lịch sử đã có giao dịch và chứng từ đảo, không trở thành “chưa từng thực hiện”. Các báo cáo phát sinh Nợ và Có có thể vẫn thể hiện hoạt động tùy cách ghi nhận và cách trình bày.

### 7.3. Bút toán khái quát

| Bước | Nợ | Có |
|---|---|---|
| Nhận có định giá | Tồn kho: 1.800.000 | Trung gian nhận hàng/hóa đơn: 1.800.000 |
| Xuất tiêu dùng | Chi phí tiêu dùng với đối tượng được giao: 450.000 | Tồn kho: 450.000 |
| Đảo xuất theo giả định | Tồn kho: 450.000 | Chi phí tiêu dùng: 450.000 |
| Đảo nhận theo giả định | Trung gian nhận hàng/hóa đơn: 1.800.000 | Tồn kho: 1.800.000 |

Đơn vị tiền tệ trong bảng là VND. Tên tài khoản mô tả ý nghĩa; mã tài khoản, cách biểu diễn đảo và tác động thực tế phải được đối chiếu theo hệ thống. Không dùng bảng này như hướng dẫn tạo bút toán thủ công thay cho đảo nghiệp vụ nguồn.

### 7.4. Nhật ký liên kết cần hoàn thiện

| Nhãn trong bài | Chứng từ thực tế cần lưu | Quan hệ cần chứng minh |
|---|---|---|
| PO-R01 | Đơn mua, dòng | Đúng vật tư và phạm vi của H017 |
| GR-R01 | Chứng từ nhận và khóa tra cứu | Tham chiếu PO-R01, lượng 24 |
| GI-R01 | Chứng từ xuất và khóa tra cứu | Đúng vật tư, lượng 6, đối tượng chi phí |
| REV-GI-R01 | Chứng từ đảo xuất | Tham chiếu đúng GI-R01 và phạm vi đảo |
| REV-GR-R01 | Chứng từ đảo nhận | Tham chiếu đúng GR-R01 và phạm vi đảo |
| FI liên quan | Các tham chiếu kế toán có phát sinh | Giá trị và đối tượng khớp với từng nghiệp vụ |

Không nhập các nhãn GR-R01 hoặc GI-R01 như thể đó là số chứng từ SAP. Đây là cách gọi trong nhật ký để người học nối với kết quả thực tế.

### 7.5. Trình tự thực hành

**Trước lần nhận:** Kiểm tra tồn 60, đúng vật tư, đơn vị tính, phạm vi và đơn mua chưa có tác động của R01. Lưu bằng chứng đầu kỳ.

**Sau lần nhận:** Ghi chứng từ nhận, mở lại dòng 24, kiểm tra lịch sử đơn mua, tồn 84 và tác động giá trị 1.800.000 VND theo giả định.

**Sau lần xuất:** Ghi chứng từ xuất, kiểm tra lượng 6, đối tượng chi phí, tồn 78 và giá trị 450.000 VND.

**Trước khi đảo:** Xác nhận chỉ đang xử lý chứng từ của H017 R01, không có giao dịch tiếp theo ngoài dữ kiện, và quy ước bài yêu cầu đảo hai bước này. Giữ nguyên bằng chứng kết quả trước đảo.

**Đảo lần xuất:** Dùng chức năng phù hợp, kiểm tra tham chiếu GI-R01, lý do và ngày theo hướng dẫn lớp. Lưu chứng từ đảo, xác minh tồn trở về 84 và ảnh hưởng chi phí của cặp xuất/đảo bằng 0 theo giả định.

**Đảo lần nhận:** Dùng chức năng phù hợp tham chiếu GR-R01. Lưu chứng từ đảo và đối chiếu tồn 60, giá trị tồn đầu và ảnh hưởng ròng của bài.

**Kết thúc:** Ghi trạng thái cuối và những chứng từ còn giữ. Không suy rằng đơn mua tự bị xóa hoặc đóng chỉ vì lần nhận đã được đảo; kiểm tra trạng thái và lịch sử của nó theo quy ước lớp.

## 8. “Dọn dữ liệu” cần có danh mục cụ thể

Không nên dùng một yêu cầu chung như “xóa hết dữ liệu đã làm”. Mỗi loại đối tượng có vòng đời và cách kết thúc riêng.

| Loại đối tượng | Cách xử lý cần xác định trong quy ước đào tạo |
|---|---|
| Chứng từ đã ghi nhận | Giữ, đảo hoặc xử lý theo quy trình nghiệp vụ; giữ liên kết và bằng chứng |
| Bản nháp hoặc nội dung chưa ghi nhận | Xóa hoặc giữ theo khả năng ứng dụng và yêu cầu bài |
| Đơn hoặc lệnh còn mở | Xác định có cần giữ cho bài sau, thay trạng thái hay xử lý theo chức năng được giao |
| Dữ liệu chủ riêng | Giữ, đánh dấu hoặc xử lý theo quy trình quản lý dữ liệu; không mặc định xóa được khi đã có lịch sử |
| Cấu hình | Hoàn nguyên giá trị theo kế hoạch được giao và kiểm chứng; không tự đổi phần dùng chung |
| Biến thể, bố cục cá nhân | Giữ hoặc dọn theo yêu cầu; không ghi đè hoặc xóa mẫu chung |
| Tệp bằng chứng | Giữ theo quy ước nộp bài và thời gian cần tra cứu |
| Tệp trung gian, bản xuất trùng | Chỉ dọn trong phạm vi của mình sau khi bảo đảm không mất bằng chứng cần thiết |
| Hàng đợi, tác vụ hoặc thông điệp | Theo quy trình của môi trường; phân biệt bản ghi theo dõi với tác động nghiệp vụ |

Đảo nghiệp vụ không thu hồi mọi đầu ra đã được gửi. Nếu một tài liệu đã được in hoặc một thông điệp đã đến hệ thống khác, cần xem quy trình cập nhật hoặc xử lý tiếp theo của kênh đó. Không coi xóa tệp trên máy mình là cách thu hồi đầu ra bên ngoài.

## 9. Khi không đảo được hoặc không rõ lần trước đã thành công

### 9.1. Không bấm lặp lại khi trạng thái chưa xác định

Nếu ứng dụng hết thời gian chờ hoặc không hiện kết quả, trước hết tìm theo chứng từ nguồn, lịch sử giao dịch và thông tin lần chạy. Một lần gọi không trả phản hồi có thể đã tạo nghiệp vụ.

Ghi lại dữ liệu đã nhập, thời điểm và thông báo. Nếu chưa đủ thông tin tra cứu, chuyển cho đầu mối lớp cùng phạm vi cụ thể thay vì tạo lại ngay cùng nghiệp vụ.

### 9.2. Thu thập nguyên nhân bị từ chối đảo

Cần giữ:

- Khóa chứng từ gốc và dòng định xử lý.
- Trạng thái gốc, lịch sử đảo và chứng từ tiếp theo.
- Ngày, kỳ, phạm vi và dữ liệu đang dùng để đảo.
- Toàn bộ mã hoặc nội dung thông báo.
- Kết quả mong muốn theo quy ước đào tạo.

Không đổi kỳ, sửa dữ liệu chủ, thay quyền hoặc cấu hình dùng chung một cách tùy ý để vượt thông báo. Thông báo có thể chỉ ra một phụ thuộc thật cần được xử lý.

### 9.3. Nếu phát hiện đã tạo trùng

Lập danh sách cả chứng từ đúng và chứng từ ngoài ý định, xác định tác động từng chứng từ và người sở hữu dữ liệu. Sau đó chọn cách xử lý được giao, có kiểm tra phụ thuộc và kết quả ròng.

Không chọn “chứng từ có số lớn nhất” làm đối tượng đảo chỉ vì nghĩ nó là lần thừa. Phải đối chiếu thời gian, dữ liệu, tham chiếu và trạng thái thực tế.

### 9.4. Ghi trạng thái còn mở một cách trung thực

Nếu đã lưu đủ bằng chứng nhưng chưa xử lý được một phụ thuộc, ghi rõ “chưa hoàn tất bước đảo” cùng lý do, tác động còn lại và đầu mối tiếp nhận. Không đánh dấu “đã dọn” chỉ vì hết buổi hoặc đóng màn hình.

## 10. Mẫu xác nhận kết thúc bài

```text
Học viên hoặc nhóm:
Bài và lần chạy:
Môi trường, client hoặc tenant:
Dữ liệu và phạm vi sử dụng:
Chứng từ nguồn:
Chứng từ đã tạo:
Bằng chứng kết quả trước xử lý kết thúc:
Yêu cầu kết thúc của bài:
Chứng từ đảo hoặc đối tượng đã dọn:
Kết quả số lượng, giá trị và trạng thái sau xử lý:
Chứng từ, dữ liệu hoặc đầu ra còn giữ:
Việc còn mở, tác động và người tiếp nhận:
Vị trí lưu hoặc nộp bằng chứng:
```

Nếu bài liên quan nhiều người, mỗi người xác nhận phạm vi của mình và nhóm tổng hợp những đối tượng dùng chung. Không để một học viên xử lý toàn bộ dữ liệu của nhóm khi chưa có phân công.

## 11. Bài tập tự kiểm tra

### Đề bài

Học viên thực hiện đúng lần nhận 24 và lần xuất 6 trong tình huống mục 7. Tồn đầu là 60, giá trị đơn vị 75.000 VND, không có giao dịch khác.

Có các sự việc sau:

1. Sau lần nhận, học viên chỉ lưu số đơn mua, không lưu số chứng từ nhận.
2. Sau lần xuất, học viên xóa tệp PDF của lần nhận và cho rằng đã “xóa dữ liệu nhận”.
3. Học viên đảo lần xuất 6 thành công, nhưng chưa đảo lần nhận 24.
4. Một người đề nghị tạo một lần xuất mới 24 để số tồn về 60, thay vì dùng quy trình đảo lần nhận.
5. Người học muốn chạy lại bài và đổi tên các tệp cũ thành R02.

Hãy trả lời:

- Cần tìm lại bằng chứng và tham chiếu nào ở sự việc 1?
- Sự việc 2 có làm thay đổi tồn và bút toán không?
- Tồn và giá trị tồn sau sự việc 3 là bao nhiêu? Ảnh hưởng chi phí của cặp xuất/đảo là gì?
- Vì sao đề xuất ở sự việc 4 chưa tương đương với đảo lần nhận?
- Lần chạy mới cần được chuẩn bị và ghi nhận ra sao?

### Gợi ý tự đối chiếu

**Sự việc 1:** Tra lịch sử đúng đơn mua, dòng và vật tư để tìm lần nhận 24 của R01. Mở chứng từ vật tư, ghi khóa đầy đủ và kiểm tra liên kết kế toán nếu có. Xác nhận chỉ có lần nhận phù hợp thay vì ghi nhận thêm để lấy số mới.

**Sự việc 2:** Xóa tệp PDF chỉ tác động tới bản tệp đó. Lần nhận vẫn còn trong hệ thống với tác động của nó. Cần khôi phục bằng chứng từ tra cứu hoặc xuất lại nếu được bài cho phép, giữ đúng thời điểm và nội dung.

**Sự việc 3:** Tồn là 60 + 24 − 6 + 6 = 84 đơn vị. Giá trị tồn theo giả định là 84 × 75.000 = 6.300.000 VND. Ảnh hưởng chi phí ròng của lần xuất và đảo xuất là 0; tác động nhận 1.800.000 VND vẫn còn. Bài chưa đạt mục tiêu đảo cả nhận và xuất.

**Sự việc 4:** Một lần xuất mới 24 có thể làm số lượng về 60 nhưng tạo loại nghiệp vụ và ảnh hưởng giá trị, chi phí hoặc tham chiếu khác. Nó không tự tạo quan hệ đảo với lần nhận, không bảo đảm xử lý tài khoản trung gian và lịch sử đơn mua đúng mục tiêu. Cần dùng quy trình nguồn và chức năng phù hợp với yêu cầu kết thúc.

**Sự việc 5:** Đổi tên tệp không tạo lần chạy mới trong SAP. Cần xác định trạng thái dữ liệu thật, hoàn tất xử lý kết thúc hoặc chọn bộ dữ liệu mới theo quy ước, dùng mã R02 và ghi các chứng từ phát sinh riêng. Giữ bằng chứng R01 cùng trạng thái cuối của nó.

## 12. Dấu hiệu cho thấy bài đã được kết thúc đúng

Người học có thể tra lại đúng chứng từ gốc, chứng từ liên quan và chứng từ đảo khi có; giải thích bằng chứng trước và sau; đối chiếu số lượng, giá trị, đối tượng và trạng thái trong phạm vi bài; đồng thời nêu rõ dữ liệu nào được giữ cho lần sau.

Kết thúc đúng không nhất thiết là đưa mọi số dư về 0 hoặc xóa mọi dấu vết. Đó là đạt trạng thái mà quy ước đào tạo yêu cầu, giữ lịch sử cần thiết và bảo đảm người tiếp nhận hiểu dữ liệu còn lại cùng tác động của nó.
