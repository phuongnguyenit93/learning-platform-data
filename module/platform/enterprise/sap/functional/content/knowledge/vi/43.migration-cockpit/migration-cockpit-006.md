# Ánh xạ mã nguồn sang mã đích và xử lý giá trị chưa có trong cấu hình

## 1. Mục tiêu và phạm vi

Trong di chuyển dữ liệu, một mã hợp lệ về định dạng vẫn có thể chỉ đến sai khách hàng, sai kho hoặc sai tài khoản. Bài học này thuộc chương **Di chuyển dữ liệu với Migration Cockpit** của SAP_FUNCTIONAL, tập trung vào cách thiết kế, xác nhận và kiểm chứng ánh xạ để dữ liệu sau nạp giữ đúng ý nghĩa nghiệp vụ.

Sau bài học, bạn có thể:

- Phân biệt ánh xạ trường, ánh xạ giá trị, bảng đối chiếu khóa đối tượng và giá trị cố định.
- Phát hiện mất thông tin khi chuẩn hóa mã, mã nguồn chưa được ánh xạ và mã đích không dùng được.
- Phân loại đúng lỗi thiếu cấu hình, thiếu dữ liệu chủ, thiếu phân quyền và sai phạm vi tổ chức.
- Sửa quy tắc, chạy lại có kiểm soát và chứng minh công nợ thuộc đúng đối tác bằng dữ liệu cấp chứng từ.

Năng lực này dùng chung cho tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics: tài khoản, trung tâm chi phí, nhà cung cấp, khách hàng, vật tư và đơn vị tổ chức phải được hiểu đúng trước khi đối chiếu bút toán giữa các phân hệ.

**Phạm vi công cụ:** SAP cung cấp Migration Cockpit qua ứng dụng Migrate Your Data trên Fiori; chức năng và đối tượng di chuyển khác nhau theo cách triển khai. Vì vậy, phải chọn tài liệu đúng phiên bản, phương án và migration object đang dùng. [SAP Learning: Migrating Data to SAP S/4HANA Cloud Private Edition](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-private-edition/migrating-data-to-sap-s-4hana-cloud-private-edition_a200507c-9d05-4e05-bc27-34b594a90acf).

Các bước trong bài là hướng dẫn học tập cho môi trường thử có thể đặt lại, không phải lệnh thao tác trên hệ thống thật. Trong tình huống CD-09, nhánh triển khai mới có thể dùng Migration Cockpit với đối tượng được hỗ trợ. Nhánh chuyển đổi hệ thống dùng công cụ và nhật ký riêng; không nạp lại dữ liệu bằng Migration Cockpit vào hệ thống vừa chuyển đổi. Hai nhánh có thể dùng cùng nguyên tắc đối chiếu nhưng không dùng chung thủ tục nạp.

## 2. Bốn lớp cần phân biệt

| Lớp | Câu hỏi cần trả lời | Ví dụ khái niệm |
|---|---|---|
| Ánh xạ trường | Nội dung trường nguồn đi vào trường đích nào? | Trường mã khách hàng nguồn được đưa vào trường tham chiếu khách hàng theo cấu trúc của đối tượng |
| Ánh xạ giá trị | Một giá trị nguồn tương ứng với giá trị đích nào? | Mã điều khoản thanh toán cũ được đổi sang mã đã được nghiệp vụ duyệt ở đích |
| Đối chiếu khóa đối tượng | Bản ghi nguồn nào đã tạo hoặc tham chiếu bản ghi đích nào? | Khách A-09 tương ứng BP-A; khoản mở AR-01 phải tham chiếu đúng đối tác đó |
| Giá trị cố định | Giá trị nào được dùng chung cho một trường trong phạm vi xác định? | Một loại chứng từ đã được duyệt cho nhóm dữ liệu di chuyển phù hợp |

Trong Mapping Tasks, **Value Mapping** dùng để xác định giá trị đích tương ứng giá trị nguồn; **Fixed Value** dùng để đặt giá trị mặc định cho trường đích. Không dùng giá trị cố định để che các trường hợp cần phân biệt theo từng dòng. [SAP Help: The Migration Process](https://help.sap.com/docs/sap_s4hana_on-premise/29193bf0ebdd4583930b2176cb993268/c67e14ff693e423aae2b96d9f3b0fc91.html).

Bảng đối chiếu khóa nghiệp vụ của dự án không nhất thiết trùng một-một với các Mapping Tasks do công cụ sinh ra. Có trường được cung cấp trực tiếp trong dữ liệu nguồn, có trường được xử lý theo nội dung đối tượng, có giá trị đích được hệ thống cấp. Hãy kiểm tra tài liệu đối tượng và lưu liên kết nguồn–đích thực tế, không tự giả định mọi mã đều sửa được trong một màn hình mapping.

### 2.1. Mã chứng từ khác mã đối tác

Trong CD-09:

- **AR-01** là khóa nguồn của một khoản phải thu, không phải mã khách hàng.
- **A-09** là mã khách hàng nguồn của khoản đó.
- **BP-A** là đối tác đích đúng của A-09 trong bài tập.
- Sau nạp còn cần ghi nhận định danh chứng từ đích thực tế để truy vết AR-01.

Do đó, quan hệ “AR-01 → BP-A” trong bảng kiểm có nghĩa khoản phải thu này thuộc BP-A. Nó không có nghĩa đổi tên AR-01 thành BP-A hoặc dùng BP-A làm số chứng từ. Các ký hiệu trên là mã học tập, không khẳng định là khóa kỹ thuật có thể nhập nguyên dạng vào mọi hệ thống SAP.

## 3. Thiết kế bảng ánh xạ có thể kiểm toán

Bảng ánh xạ cần thể hiện đủ ngữ cảnh để một mã không bị hiểu nhầm giữa các hệ thống, đối tượng hoặc đơn vị tổ chức.

| Thông tin | Mục đích kiểm soát |
|---|---|
| Hệ thống nguồn, loại đối tượng, phạm vi tổ chức | Tạo không gian định danh; tránh ghép nhầm các mã giống nhau |
| Mã nguồn nguyên gốc | Giữ bằng chứng trước mọi biến đổi |
| Mã sau chuẩn hóa và quy tắc chuẩn hóa | Chỉ ra chính xác ký tự nào đã được đổi hoặc loại bỏ |
| Khóa đích, loại đối tượng đích | Xác định đối tượng cần tham chiếu, không chỉ tên hiển thị |
| Phạm vi hiệu lực, ngày hiệu lực nếu có | Kiểm tra mã có dùng được tại thời điểm và tổ chức cần nạp |
| Căn cứ lựa chọn | Tài liệu nghiệp vụ, dữ liệu chủ, cấu hình đã được duyệt |
| Phiên bản, người sửa, người kiểm tra | Tách trách nhiệm và tái hiện được từng lượt chạy |
| Kết quả kiểm tra, trạng thái phê duyệt | Phân biệt đề xuất với ánh xạ đã được chấp thuận |

Khóa tra cứu nên giữ những thành phần thực sự cần phân biệt, chẳng hạn:

```text
(hệ thống nguồn, loại đối tượng, đơn vị tổ chức, mã nguồn nguyên gốc)
    -> khóa đích đã được duyệt
```

Không bắt buộc mọi đối tượng đều dùng đủ bốn thành phần. Chọn theo ý nghĩa thực tế, nhưng phải chứng minh khóa đủ phân biệt. Với mã vật tư, mã kho và đơn vị tổ chức, một thành phần riêng lẻ có thể không đủ. Khóa tồn kho đích PL1/K01/M01/L01 trong CD-09 phải được kiểm theo đầy đủ tổ hợp do bộ dữ liệu quy định, không rút còn mỗi M01.

### 3.1. Quy tắc chuẩn hóa an toàn

1. Lưu mã nguồn gốc dưới dạng văn bản. Không để công cụ bảng tính tự bỏ số 0 đầu mã hoặc chuyển mã thành số.
2. Chỉ bỏ khoảng trắng, đổi chữ hoa/thường hoặc thay ký tự khi đã chứng minh không làm đổi định danh.
3. Chạy kiểm tra trùng khóa sau chuẩn hóa trước khi ghép với đích.
4. Chặn mọi dòng có nhiều ứng viên đích; không lấy “dòng đầu tiên tìm thấy”.
5. Mã chưa biết phải được đưa vào danh sách ngoại lệ; không tự gán mã chung để vượt lỗi.
6. Mọi thay đổi quy tắc phải có phiên bản và kiểm tra lại các dòng đã từng đúng.

Ví dụ A-09 và B-09 đều chứa “09”. Nếu chỉ giữ phần số cuối, hai khách hàng trở thành một khóa. Việc bổ sung hai dòng mapping bằng tay sau đó chưa chắc sửa được gốc lỗi, vì dữ liệu đã mất dấu hiệu phân biệt.

### 3.2. Quan hệ nhiều nguồn về một đích

Có thể có trường hợp nghiệp vụ chủ động hợp nhất nhiều mã phân loại cũ vào một mã mới. Chỉ chấp nhận khi có quyết định, đánh giá tác động và cách truy vết mã cũ.

Không suy rộng điều đó cho mọi đối tượng. Trong CD-09, A-09 và B-09 là hai khách hàng riêng với công nợ và hạn thanh toán khác nhau. Không được gộp hai mã này. Với mỗi mã khách hàng nguồn trong bài, phải có đúng một đối tác đích phù hợp và không có va chạm do chuẩn hóa.

## 4. Xử lý mã chưa có: trước hết xác định thiếu ở đâu

“Không tìm thấy mã đích” chưa đủ để kết luận phải tạo thêm cấu hình. Hãy ghi lại tên đối tượng, trường, mã nguồn, mã đích dự kiến, phạm vi tổ chức và thông báo nguyên gốc rồi phân loại.

| Tình huống | Dấu hiệu cần kiểm | Cách xử lý phù hợp |
|---|---|---|
| Thiếu ánh xạ | Đích đúng đã tồn tại nhưng giá trị nguồn chưa có trong bảng ánh xạ | Bổ sung quan hệ sau khi chủ dữ liệu duyệt; kiểm lại các dòng cùng quy tắc |
| Sai dữ liệu nguồn | Mã gõ sai, mất tiền tố, khác định dạng đã thỏa thuận | Sửa ở bộ dữ liệu được quản lý; giữ giá trị gốc và lý do sửa |
| Thiếu cấu hình | Chưa có giá trị cấu hình hợp lệ cho ý nghĩa nghiệp vụ cần di chuyển | Đội chức năng đánh giá dùng mã hiện có hay bổ sung theo quy trình thay đổi |
| Thiếu dữ liệu chủ | Chưa có BP, vật tư hoặc trung tâm chi phí cần tham chiếu | Hoàn tất đối tượng tiền nhiệm và kiểm tra phạm vi sử dụng trước khi nạp đối tượng phụ thuộc |
| Sai phạm vi hoặc hiệu lực | Mã tồn tại nhưng không dùng được cho công ty, nhà máy, tổ chức hoặc ngày cần thiết | Kiểm tra quan hệ tổ chức, trạng thái, hiệu lực; không chỉ kiểm “có mã” |
| Không thấy trong trợ giúp giá trị | Chưa rõ là thiếu dữ liệu, bộ lọc hay quyền tra cứu | Kiểm tra quyền và bộ lọc với người phụ trách trước khi yêu cầu tạo mã mới |
| Khác tên hiển thị hoặc ngôn ngữ | Mã nhìn thấy không giống cách ghi trong tài liệu cấu hình | Đối chiếu khóa kỹ thuật và ý nghĩa bằng tài liệu đúng phiên bản |

SAP đã ghi nhận trường hợp thiếu quyền dùng value help cho một số mapping tasks trong phương án staging của Public Edition 2308 trở lên. Vì vậy, không thấy lựa chọn chưa chứng minh dữ liệu chưa tồn tại. [SAP KBA 3344907, bản xem trước](https://userapps.support.sap.com/sap/support/knowledge/en/3344907).

SAP cũng có KBA về giá trị đích trong mapping khác giá trị được duy trì trong cấu hình theo ngôn ngữ. Khi gặp biểu hiện này, cần tra tài liệu được cấp quyền thay vì tự suy đoán mã thay thế. [SAP KBA 3321462, bản xem trước](https://userapps.support.sap.com/sap/support/knowledge/en/3321462).

### 4.1. Quyết định khi thực sự thiếu cấu hình

Thực hiện theo chuỗi:

1. **Làm rõ ý nghĩa nguồn:** mã đó kiểm soát điều gì, tác động đến hạch toán, thuế, ngày đến hạn hoặc quy trình nào?
2. **Kiểm tra mã hiện có:** chỉ tái sử dụng nếu tương đương nghiệp vụ; tên gần giống chưa đủ.
3. **Lập yêu cầu thay đổi nếu cần:** xác định người sở hữu, phạm vi ảnh hưởng và các phân hệ liên quan.
4. **Cấu hình trong môi trường được phép:** dùng quy trình cấu hình và chuyển thay đổi phù hợp mô hình triển khai.
5. **Kiểm chứng tại hệ thống đích cần nạp:** mã phải hiện hữu và dùng được ở đúng phạm vi; việc đã cấu hình ở hệ thống khác chưa đủ.
6. **Cập nhật bảng ánh xạ, mô phỏng và kiểm thử lại:** lưu kết quả cùng phiên bản mới.

Không tạo hàng loạt giá trị cấu hình chỉ vì nguồn có nhiều mã cũ. Một số mã có thể đã lỗi thời hoặc sai dữ liệu. Cũng không đổi sang tài khoản, điều khoản thanh toán hay kho bất kỳ chỉ để lượt nạp chạy xong. Đó là thay đổi nghiệp vụ, không phải sửa kỹ thuật đơn thuần.

## 5. Quy trình xử lý Mapping Tasks trong một lượt thử

Dưới đây là trình tự kiểm soát, không thay thế hướng dẫn của đối tượng ở phiên bản đang dùng.

### Bước 1: Chốt đầu vào và điều kiện tiên quyết

Ghi mã lượt chạy, thời điểm trích xuất, hệ thống/client đích, phương án nạp, phiên bản đối tượng và phiên bản bảng ánh xạ. Kiểm tra tài liệu migration object về trường bắt buộc, đối tượng tiền nhiệm và hậu xử lý. Không đổi đồng thời dữ liệu nguồn và quy tắc mà không ghi lại riêng.

### Bước 2: Kiểm tra trước khi đưa vào công cụ

Đối chiếu tập mã nguồn với bảng ánh xạ đã duyệt:

- Mã nào chưa có đích?
- Mã nào có hơn một đích trong cùng phạm vi?
- Nhiều mã gốc nào đang bị co thành một mã chuẩn hóa?
- Mã đích nào thiếu hoặc không dùng được?
- Trường bắt buộc nào rỗng?
- Khoản mở nào mất tham chiếu đối tác, chứng từ, tài khoản hoặc hạn thanh toán?

Các số đếm này là kiểm soát do dự án thiết kế, không phải khẳng định tên chỉ số có sẵn trong giao diện SAP.

### Bước 3: Xử lý tác vụ và kiểm tra đề xuất

Trong dự án/đối tượng phù hợp, mở các Mapping Tasks được sinh ra, so sánh giá trị nguồn và đích với bảng đã duyệt. Với Fixed Value, kiểm tra phạm vi các bản ghi sẽ chịu cùng giá trị. Không xác nhận hàng loạt chỉ vì công cụ đề xuất giữ nguyên mã.

Nếu phiên bản hỗ trợ tải lên mapping values, dùng đúng mẫu tải từ tác vụ liên quan. Tài liệu SAP có tùy chọn tự đặt các giá trị tải lên thành Confirmed; chỉ dùng khi đã có bước kiểm tra nghiệp vụ tương ứng, vì trạng thái kỹ thuật không thay chữ ký của chủ dữ liệu. [SAP Help: Uploading Mapping Values](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/fffc3fc11ad94036a6be3e6b9af95a47.html).

### Bước 4: Mô phỏng và phân tích lỗi

Mô phỏng trước khi nạp trong bài thử này. Tách lỗi ánh xạ, lỗi dữ liệu nguồn, lỗi cấu hình, lỗi dữ liệu chủ và lỗi quyền. Với mỗi lỗi, ghi rõ sửa ở lớp nào và đối tượng phụ thuộc nào phải kiểm tra lại.

Mô phỏng thành công chưa chứng minh khoản phải thu thuộc đúng khách hàng. Hai BP có thể đều hợp lệ, khiến ánh xạ bị hoán đổi vẫn không bị kiểm tra kỹ thuật chặn. Cần bộ kiểm nghiệp vụ độc lập.

### Bước 5: Nạp có kiểm soát và đối chiếu tại đích

Sau khi đủ điều kiện, thực hiện lượt nạp thử theo thứ tự phụ thuộc đã xác định. Lưu kết quả của từng đối tượng và liên kết nguồn–đích. Kiểm tra tại ứng dụng nghiệp vụ phù hợp, không chỉ nhìn tổng số dòng thành công.

Theo hướng dẫn SAP, tài liệu migration object có phần Post-Processing chỉ ra ứng dụng dùng để kiểm tra dữ liệu đã di chuyển. [SAP Learning: Permission to Migrate Data](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-private-edition/migrating-data-to-sap-s-4hana-cloud-private-edition_a200507c-9d05-4e05-bc27-34b594a90acf).

## 6. Sửa mapping không đồng nghĩa sửa chứng từ đã nạp

Cần phân biệt ba trạng thái:

| Trạng thái | Phạm vi xử lý |
|---|---|
| Chưa nạp, còn ở dữ liệu chuẩn bị hoặc mapping | Sửa bộ dữ liệu/quy tắc được quản lý rồi kiểm tra lại |
| Chỉ mô phỏng, chưa tạo dữ liệu nghiệp vụ đích | Sửa nguyên nhân, xử lý lại các bước cần thiết và mô phỏng lại |
| Đã tạo dữ liệu nghiệp vụ đích | Phải xử lý dữ liệu đã tạo bằng thủ tục được hỗ trợ trước khi nạp lại |

Không giả định sửa mapping sẽ tự chuyển khoản mở đã tồn tại từ BP sai sang BP đúng. Không giả định xóa dữ liệu chuẩn bị hoặc xóa mapping sẽ xóa chứng từ đích.

Trong môi trường thử CD-09, giữ nhật ký R1, đánh dấu hai dòng sai, sửa bảng ánh xạ, rồi dùng thủ tục đặt lại hoặc đảo hợp lệ đã được chuẩn bị cho môi trường thử trước R2. Không sửa trực tiếp bảng cơ sở dữ liệu, không nạp thêm hai khoản mới để “bù” cho hai khoản sai.

Nếu một lượt chỉ thành công một phần, phải xác định chính xác bản ghi đã tạo và bản ghi bị từ chối trước khi chọn tập tải lại. Chạy lại cùng đầu vào chỉ được coi là đạt yêu cầu khi quy trình kiểm soát giữ đúng một khoản nghiệp vụ có hiệu lực cho mỗi khóa nguồn, không sinh công nợ trùng. Đây là yêu cầu cần kiểm chứng, không phải bảo đảm mọi lần tải lại của công cụ đều tự chống trùng.

## 7. Thực hành CD-09: phát hiện ánh xạ hợp lệ nhưng sai đối tác

### 7.1. Đề bài

Công ty **CT09**, tiền tệ **VND**, chốt dữ liệu nguồn lúc **20:00 ngày 30/09/2026, giờ Việt Nam**. Đích là môi trường thử có thể đặt lại. Các giá trị dưới đây tính bằng **triệu đồng**.

Chỉ sử dụng nhánh khoản phải thu sau để kiểm tra ánh xạ:

| Khóa khoản mở nguồn | Khách hàng nguồn | Đối tác đích đúng | Giá trị | Hạn thanh toán |
|---|---|---|---:|---|
| AR-01 | A-09 | BP-A | 80 | 25/09/2026, đã quá hạn tại lúc chốt |
| AR-02 | B-09 | BP-B | 50 | 12/10/2026, chưa đến hạn |

Ở R1, bước chuẩn hóa rút cả A-09 và B-09 thành khóa **09**. Sau khi sửa tay bảng ánh xạ, người thực hiện ghép nhầm AR-01 sang BP-B và AR-02 sang BP-A. Có hai khoản phải thu, tổng 130; sổ cái vẫn cân. Bộ số kiểm soát của toàn tình huống có tổng Nợ và Có cùng bằng 350.

Thực hiện các yêu cầu trên bảng kiểm hoặc môi trường thử được giao:

1. Chỉ ra gốc lỗi chuẩn hóa và lỗi ghép sau khi sửa tay.
2. Lập bảng ánh xạ khách hàng đúng, đồng thời giữ quan hệ truy vết từng khoản mở.
3. Tính chênh lệch theo đối tác với quy ước **đích trừ nguồn**.
4. Đề xuất thủ tục làm sạch tác động R1 trước R2, không nạp chồng.
5. Trong **nhánh thử riêng**, bỏ một trường bắt buộc của BP-B theo tài liệu đối tượng đang dùng. Ghi tên trường thực tế, thông báo và kết quả; không tự đặt một tên trường SAP không được môi trường đó yêu cầu.
6. Xác định thứ tự tải lại sau lỗi BP-B; chứng minh bản ghi đã thành công không bị tạo thêm.
7. Sau R2 đúng, dùng **bản sao thử riêng** để thu 20 cho AR-01. Số dư tiền gửi trước thử là 40. Xác định kết quả cần kiểm tra, tách khỏi ảnh số dư lúc chốt.

Không cho phép sai khóa, số lượng khoản hoặc giá trị trên bất kỳ khoản mở nào. Các nhánh thử độc lập không cộng dồn vào nhau.

### 7.2. Bộ bằng chứng cần nộp

- Bảng mã nguồn gốc, mã sau chuẩn hóa, đích R1, đích đúng và nguyên nhân.
- Nhật ký R1; phiên bản bảng ánh xạ sửa cho R2.
- Bằng chứng đặt lại/đảo hợp lệ và kiểm tra trạng thái đích trước R2.
- Báo cáo theo đối tác và từng khoản mở, có khóa nguồn, định danh chứng từ đích, giá trị, hạn thanh toán, tài khoản thực tế.
- Kết quả nhánh BP-B thiếu trường và xác nhận đối tượng phụ thuộc được xử lý đúng thứ tự.
- Kiểm tra lặp cùng đầu vào không sinh thêm khoản; kết quả thu thử riêng.
- Người thực hiện, người kiểm tra, thời điểm và các ngoại lệ còn mở.

Không có mã tài khoản kỹ thuật cụ thể trong đề. Khi thử trên hệ thống được giao, ghi lại tài khoản đối chiếu và tài khoản chứng từ thực tế để đối chiếu với thiết kế đã được duyệt, không tự bịa số tài khoản.

## 8. Tự đối chiếu kết quả thực hành

### 8.1. Gốc lỗi và bảng đúng

Có hai lỗi nối tiếp:

- Chuẩn hóa mất tiền tố phân biệt, làm A-09 và B-09 va chạm tại 09.
- Bảng sửa tay không được kiểm lại bằng khách hàng gốc và chứng từ nên hoán đổi đối tác.

Bảng đúng phải giữ được cả quan hệ khách hàng và quan hệ chứng từ:

| Khách nguồn | Đích đúng | Khoản nguồn tham chiếu | Giá trị | Hạn phải giữ nguyên |
|---|---|---|---:|---|
| A-09 | BP-A | AR-01 | 80 | 25/09/2026 |
| B-09 | BP-B | AR-02 | 50 | 12/10/2026 |

Không dùng 09 làm khóa duy nhất. Bổ sung ngữ cảnh nếu cần và chạy kiểm tra va chạm trước khi ghép. Việc tên BP có vẻ hợp lý hoặc mã BP tồn tại không chứng minh đã chọn đúng đối tác.

### 8.2. Vì sao tổng đúng vẫn phải từ chối R1?

| Đối tác | Nguồn theo quan hệ đúng | Đích R1 | Chênh lệch đích − nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | −30 |
| BP-B | 50 | 80 | +30 |
| Tổng | 130 | 130 | 0 |

Tổng 130 không đổi, tổng sổ cái vẫn cân, nhưng AR-01 quá hạn đang thuộc BP-B thay vì BP-A. Rủi ro không chỉ ở báo cáo công nợ: thu tiền, nhắc nợ và xử lý tranh chấp cũng có thể nhắm sai khách hàng.

Bộ đối chiếu phải xuống ít nhất các mức sau:

1. Số khoản có hiệu lực: AR-01 một khoản, AR-02 một khoản.
2. Khóa nguồn → chứng từ đích → đối tác đúng.
3. Giá trị từng khoản: 80 và 50, không chỉ tổng 130.
4. Hạn thanh toán và trạng thái quá hạn tại thời điểm chốt.
5. Tài khoản và phạm vi công ty phù hợp.

### 8.3. R2 và nhánh BP-B bị từ chối

R2 chỉ đạt sau khi tác động R1 đã được xử lý hợp lệ, ánh xạ sửa đã được kiểm tra độc lập và hai khoản đúng được xác nhận. Khi chạy lại cùng đầu vào, kết quả cuối vẫn là hai khoản có hiệu lực, không phải bốn khoản. Nhật ký và dấu vết đảo của R1, nếu có, phải được giữ và phân biệt với khoản còn hiệu lực.

Trong nhánh riêng thiếu trường bắt buộc, BP-B phải bị từ chối theo kiểm tra của đối tượng. Không gán tạm AR-02 sang BP-A để đi tiếp. Sửa trường thiếu, xử lý lại BP-B, kiểm tra BP-B sẵn sàng ở phạm vi cần thiết rồi mới xử lý khoản AR-02 phụ thuộc. Đối chiếu log thực tế để xác nhận AR-02 đã bị chặn/từ chối hay chưa được đưa vào nạp; không suy đoán từ trạng thái tổng.

BP-A hoặc các bản ghi đã thành công trong nhánh đó không được nạp lại mù quáng. Tập xử lý lại phải căn cứ trạng thái thực tế và khả năng của phương án, đối tượng đang dùng.

### 8.4. Thu thử và ảnh số dư chốt

Trong bản sao sau R2, thu 20 cho AR-01 cho kết quả kỳ vọng:

| Chỉ tiêu | Trước thử | Sau thử |
|---|---:|---:|
| Công nợ BP-A của AR-01 | 80 | 60 |
| Công nợ BP-B của AR-02 | 50 | 50 |
| Tiền gửi | 40 | 60 |

Phải chứng minh khoản thu xử lý đúng AR-01. Hình thức thể hiện khoản còn mở/đã bù trừ còn tùy cách ghi nhận thanh toán được dùng trong bài thử, nên không suy số dòng kỹ thuật chỉ từ số dư 60. Giao dịch thử không được đưa vào biên bản số dư tại 20:00.

Tương tự, không nhập thêm số dư tổng phải thu nếu khoản mở đã tạo số dư tài khoản đối chiếu tương ứng. Sửa đúng khóa không được làm phát sinh lần thứ hai cùng giá trị.

## 9. Tiêu chí kết thúc và bàn giao

Chỉ kết luận ánh xạ đạt khi:

- Không còn mã nguồn chưa xử lý hoặc quan hệ nhiều nghĩa chưa được duyệt.
- Khóa đích tồn tại, đúng ý nghĩa, đúng phạm vi và dùng được.
- Không mất phân biệt do chuẩn hóa; trường bắt buộc đầy đủ.
- Khoản mở đúng đối tác, chứng từ, hạn thanh toán, tài khoản và số tiền.
- R2 không nạp chồng R1; kiểm tra lặp không sinh thêm khoản có hiệu lực.
- Ngoại lệ cấu hình có người sở hữu và bằng chứng đã xử lý hoặc đang bị chặn.
- Dữ liệu chốt và giao dịch thử được tách rõ.

Trưởng tài chính ký đối chiếu công nợ và sổ cái; người thực hiện mapping không tự thay chữ ký này bằng trạng thái Confirmed. Nhật ký kỹ thuật chứng minh công cụ đã làm gì, báo cáo đối chiếu chứng minh dữ liệu có đúng hay không, còn biên bản quyết định của dự án ghi nhận có vận hành hay không.

Với đồng hồ CD-09, sửa mapping xong chưa đủ để tiếp tục nếu hết cửa sổ an toàn: mốc quyết định cuối là **22:45**; ước lượng xác nhận R2 tới **23:10** không đáp ứng. Phải giữ bằng chứng lỗi và chuyển quyết định cho đúng vai trò, không lấy tổng cân bằng hoặc trạng thái nạp thành công để đề nghị bỏ qua sai khóa.

## 10. Ghi nhớ

Một ánh xạ đạt yêu cầu cần trả lời được ba câu hỏi: **đúng giá trị nào, đúng đối tượng nào, và chứng minh bằng bản ghi nào?** Khi mã chưa dùng được, xác định đúng lớp thiếu trước khi sửa. Sau khi đã tạo dữ liệu đích, xử lý cả tác động của lượt cũ rồi mới chạy lại. Đối chiếu tổng là bước mở đầu; đối chiếu khóa và chứng từ mới phát hiện được lỗi hoán đổi như R1.
