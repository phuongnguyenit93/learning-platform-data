# Chọn dữ liệu mẫu theo người học và cô lập đầu ra để tránh tác động bài thực hành của người khác

## 1. Mục tiêu của việc cô lập bài thực hành

Trong một môi trường SAP dùng chung, hai học viên có thể dùng cùng công ty, nhà máy, tài khoản kế toán hoặc bộ dữ liệu mẫu. Nếu cùng sửa một vật tư, ghi nhận vào cùng một lệnh hoặc dùng cùng một đơn mua, kết quả của người này có thể làm thay đổi điều kiện bài của người khác.

**Cô lập bài thực hành** là thiết kế dữ liệu, phạm vi thao tác và đầu ra để mỗi người biết mình được dùng gì, đã tạo gì và kết quả nào thuộc lần chạy của mình. Mục tiêu là thực hành lặp lại được, giải thích được sai lệch và giữ ổn định bài của những người khác.

Trong **SAP_FUNCTIONAL**, một bài học có thể đi qua tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Vì vậy, cô lập không chỉ là đặt tên khác cho vật tư. Cần giữ liên kết giữa dữ liệu chủ, chứng từ, bút toán và kết quả báo cáo xuyên phân hệ.

Sau bài này, người học có thể:

- Chọn dữ liệu dùng chung và dữ liệu cần tách riêng.
- Thiết kế cách nhận diện theo học viên, bài và lần chạy.
- Ghi lại số chứng từ thực tế thay vì đoán số hệ thống sẽ cấp.
- Cô lập bộ lọc, tệp xuất và các đầu ra có thể phát sinh khi lưu giao dịch.
- Kiểm tra điều kiện trước, sau và khi chạy lại bài mà không làm sai dữ liệu của người khác.

## 2. Hiểu mức cô lập trước khi chọn dữ liệu

Không phải mọi môi trường học tập có cùng mức tách biệt.

| Mô hình học tập | Điều đã tách | Điều vẫn cần kiểm tra |
|---|---|---|
| Cùng hệ thống, cùng client hoặc tenant | Có thể chỉ khác tài khoản đăng nhập | Dữ liệu chủ, chứng từ, cấu hình, số dư và đầu ra có thể dùng chung |
| Cùng môi trường, có bộ dữ liệu theo học viên | Một số đối tượng hoặc tham chiếu đã được phân bổ | Các phụ thuộc và tác động tổng hợp vẫn có thể dùng chung |
| Môi trường riêng được cung cấp | Phạm vi tách biệt theo thiết kế cung cấp | Kết nối, dữ liệu mẫu, cơ chế reset và quyền vẫn phải xác nhận |
| Bài cấu hình theo nhóm và khung giờ | Tách trách nhiệm hoặc thời gian sửa | Giá trị cấu hình có thể ảnh hưởng các nhóm khác sau đó |

Tên tài khoản riêng không tự tạo vùng dữ liệu riêng. Ghi tên học viên vào mô tả cũng không tạo quyền truy cập hoặc khóa phạm vi hệ thống; đó chỉ là một cách nhận diện nếu được dùng đúng.

### Client riêng cũng có giới hạn

Trong mô hình ABAP, một số thiết lập customizing có thể áp dụng xuyên client. SAP nêu rằng thay đổi các đối tượng này có thể ảnh hưởng mọi client trong hệ thống. Vì vậy, không suy rằng “khác client” đồng nghĩa được tự do đổi mọi cấu hình. [SAP Help — Cross-Client Customizing](https://help.sap.com/docs/ABAP_PLATFORM_NEW/27812d1fd8db4cdf98b4f25994e717ea/4ec36eacd8f9657fe10000000a42189b.html).

Việc cấp hoặc sao chép client, tenant và môi trường là phần chuẩn bị của đơn vị quản lý phòng thực hành. Người học sử dụng phạm vi đã được giao, không tự coi tạo thêm đơn vị tổ chức hoặc đổi thiết lập dùng chung là cách cô lập một bài nghiệp vụ.

## 3. Chia dữ liệu thành ba nhóm sử dụng

### 3.1. Dữ liệu nền dùng chung, chỉ đọc trong bài

Đây là các đối tượng mà bài dùng để tham chiếu nhưng học viên không được yêu cầu thay đổi. Ví dụ có thể là công ty, nhà máy, tiền tệ, lịch, tài khoản hoặc những dữ liệu nền khác đã được chuẩn bị.

“Chỉ đọc” ở đây là quy tắc của bài. Quyền hệ thống thực tế cần do đơn vị quản lý môi trường xác nhận. Nếu người học nhìn thấy nút sửa, điều đó không tự mở rộng phạm vi bài.

Trước khi dùng chung, cần biết thuộc tính nào ảnh hưởng bài. Ví dụ, một nhà cung cấp mẫu có thể được dùng chung cho nhiều đơn mua nếu thông tin đối tác không bị sửa trong quá trình học. Nếu bài yêu cầu đổi điều kiện thanh toán của đối tác, nên chuẩn bị đối tác riêng hoặc phương án được giảng viên giao.

### 3.2. Dữ liệu chủ riêng theo học viên hoặc nhóm

Cần tách riêng khi dữ liệu sẽ được thay đổi, bị tiêu hao hoặc là căn cứ quan trọng của kết quả. Ví dụ:

- Vật tư và tồn kho khi bài yêu cầu kiểm tra số lượng chính xác.
- Khách hàng hoặc nhà cung cấp khi bài yêu cầu thay đổi thuộc tính của đối tác.
- Định mức, tuyến công nghệ hoặc dữ liệu liên quan khi bài thực sự yêu cầu sửa chúng.
- Đối tượng tập hợp chi phí khi kết quả cần được theo dõi riêng và môi trường hỗ trợ phương án đó.

Không phải mọi bài đều cần tạo mới toàn bộ dữ liệu chủ. Tạo quá nhiều bản sao có thể làm tăng công việc chuẩn bị và vẫn không tách được những phụ thuộc dùng chung. Chọn mức tách dựa trên điều gì sẽ bị thay đổi và cách đánh giá kết quả.

### 3.3. Chứng từ và đầu ra riêng theo lần chạy

Ngay cả khi dùng chung dữ liệu nền, mỗi học viên nên tạo hoặc được giao các chứng từ riêng: đơn mua, đơn bán, lệnh, hóa đơn hoặc bút toán theo phạm vi bài.

Một lần chạy còn tạo các đầu ra khác như báo cáo, tệp xuất, bản xem trước, yêu cầu in, thông điệp tích hợp hoặc lịch xử lý. Chúng cũng cần có phạm vi và cách nhận diện. Một bài đã tách đơn mua nhưng dùng chung biến thể báo cáo rồi ghi đè bộ lọc vẫn có thể làm người khác mất điều kiện kiểm tra.

| Đối tượng | Khi có thể dùng chung | Khi cần tách hoặc điều phối |
|---|---|---|
| Công ty, nhà máy | Bài chỉ dùng để thực hiện giao dịch theo thiết kế | Bài yêu cầu thay đổi cấu trúc hoặc quy tắc tổ chức |
| Nhà cung cấp | Chỉ tham chiếu, không sửa thuộc tính | Bài sửa thông tin đối tác hoặc cần đối chiếu công nợ riêng |
| Vật tư | Chỉ xem hoặc kết quả không phụ thuộc tồn riêng | Có nhận, xuất, định giá hoặc đổi thuộc tính ảnh hưởng bài |
| Đơn mua, đơn bán, lệnh | Bài làm nhóm có phân công rõ | Các học viên thực hành độc lập |
| Biến thể, bố cục báo cáo | Được cung cấp làm mẫu chỉ đọc | Học viên cần lưu bộ lọc hoặc chỉnh cách trình bày |
| Thiết lập cấu hình | Bài minh họa chỉ xem hoặc có lịch điều phối | Các nhóm cần các giá trị khác nhau |

## 4. Thiết kế quy ước nhận diện phù hợp với SAP

### 4.1. Dùng ba thành phần nhận diện

Một quy ước dễ truy vết nên thể hiện:

1. Mã học viên hoặc nhóm được cấp, ví dụ H017.
2. Mã bài hoặc tình huống, ví dụ P2P01.
3. Mã lần chạy, ví dụ R01 hoặc R02.

Một nhãn học tập có thể là `H017-P2P01-R01`. Nhãn này dùng trong sổ theo dõi, tên tệp và trường tham chiếu phù hợp khi ứng dụng cho phép. Nó không phải mã bắt buộc của SAP và không đảm bảo hợp lệ trong mọi trường.

### 4.2. Tôn trọng chiều dài, ký tự và cách cấp số của từng đối tượng

Không đưa nguyên một nhãn dài vào mọi mã kỹ thuật. Mỗi đối tượng có quy tắc khác nhau về độ dài, ký tự, phạm vi duy nhất và cách cấp số.

Phải phân biệt:

- **Mã do người dùng nhập:** chỉ dùng mã đã được phân bổ và phù hợp quy tắc của đối tượng.
- **Số do hệ thống cấp:** để hệ thống cấp, rồi ghi lại tham chiếu đầy đủ.
- **Trường mô tả hoặc tham chiếu:** dùng để hỗ trợ nhận diện, không thay thế khóa chứng từ.

SAP phân biệt cấp số nội bộ và cấp số bên ngoài trong các phạm vi áp dụng. Vì vậy, không thể tự gán tiền tố học viên vào số chứng từ được hệ thống cấp, hoặc thay đổi dải số chỉ để làm bài dễ nhìn hơn. [SAP Learning — Document Number Ranges](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/configuring-the-header-and-line-items-of-financial-accounting-fi-documents).

Không suy số tiếp theo từ chứng từ của bạn học. Trong môi trường dùng chung, người khác có thể tạo chứng từ xen giữa; khoảng trống số cũng không chứng minh một giao dịch của mình đã bị mất.

### 4.3. Ghi khóa chứng từ đủ ngữ cảnh

Đối với mỗi kết quả, lưu những thành phần khóa mà loại chứng từ cần để tra cứu, ví dụ số chứng từ cùng năm hoặc đơn vị tổ chức khi có liên quan. Không mặc định một chuỗi số là duy nhất cho mọi loại chứng từ và mọi môi trường.

Bảng theo dõi minh họa:

| Học viên | Bài | Lần chạy | Đối tượng | Tham chiếu thực tế | Trạng thái |
|---|---|---|---|---|---|
| H017 | P2P01 | R01 | Vật tư riêng | Mã được cấp theo quy ước lớp | Đã kiểm tra thuộc tính |
| H017 | P2P01 | R01 | Đơn mua | Số thực tế sau khi tạo | Đã tạo |
| H017 | P2P01 | R01 | Nhận hàng | Khóa chứng từ thực tế | Đã đối chiếu |
| H017 | P2P01 | R01 | Kế toán | Tham chiếu chứng từ liên quan | Khớp theo giả định bài |

Các ô “số thực tế” phải được thay bằng kết quả thật khi làm bài. Không coi một số minh họa trong tài liệu là chứng từ có sẵn của mình.

## 5. Kiểm tra dữ liệu trước khi bắt đầu

Một bộ dữ liệu phù hợp phải đủ để chạy bài, đồng thời không mang theo trạng thái cũ làm sai kỳ vọng.

### 5.1. Kiểm tra phạm vi

Xác nhận đúng môi trường, client hoặc tenant, công ty, nhà máy, kho và vai trò. Nếu lớp dùng nhiều hệ thống có giao diện giống nhau, thông tin môi trường phải xuất hiện trong nhật ký bài.

### 5.2. Kiểm tra thuộc tính dữ liệu chủ

Tùy bài, cần đối chiếu đơn vị tính, loại vật tư, dữ liệu mua hoặc bán, thuộc tính định giá, đối tác, đối tượng chi phí và hiệu lực. Không sao chép dữ liệu mẫu chỉ theo tên mô tả rồi bỏ qua thuộc tính khác biệt.

Nếu sao chép một đối tượng mẫu theo hướng dẫn của lớp, cần kiểm tra các thuộc tính đã được mang sang, kể cả thông tin mặc định hoặc đầu ra liên quan. Sao chép thành công chưa chứng minh đối tượng mới phù hợp với bài.

### 5.3. Kiểm tra trạng thái giao dịch

Xác nhận đơn mua chưa được nhận lượng của lần chạy này; lệnh chưa bị sử dụng trong bài khác; hóa đơn hoặc chứng từ đảo chưa tồn tại ngoài dự kiến.

Các trạng thái cần được ghi theo ý nghĩa. “Có đơn mua” chưa đủ nếu đơn đã hoàn tất, bị khóa hoặc có lịch sử nhận không phù hợp với dữ kiện ban đầu.

### 5.4. Ghi mốc ban đầu

Ghi số lượng, giá trị và trạng thái trong đúng phạm vi. Nếu phải dùng chung đối tượng, cần có cách phân biệt tác động của mình bằng chứng từ và quy tắc đối chiếu; chỉ chụp một tổng số dư sẽ khó giải thích khi người khác phát sinh giao dịch.

## 6. Ví dụ: hai học viên nhận và xuất vật tư độc lập

### 6.1. Bộ dữ kiện

Học viên H017 và H018 cùng dùng một nhà máy học tập đã được giao. Mỗi người có vật tư riêng và đơn mua riêng. Các mã dưới đây là nhãn minh họa; khi thực hành dùng mã hợp lệ đã được cấp.

| Dữ kiện | H017, lần R01 | H018, lần R01 |
|---|---|---|
| Vật tư | MAT-H017 | MAT-H018 |
| Đơn mua | PO của H017 | PO của H018 |
| Tồn đầu vật tư tương ứng | 20 đơn vị | 20 đơn vị |
| Nhận theo đơn mua | 30 đơn vị | 30 đơn vị |
| Xuất tiêu dùng trong bài | 5 đơn vị | 5 đơn vị |
| Giá trị đơn vị dùng tính trong bài | 100.000 VND | 100.000 VND |
| Đối tượng nhận chi phí | Đối tượng đã được giao cho H017 | Đối tượng đã được giao cho H018 |

Giả định cả hai lần nhận đều có định giá vào tồn kho, lần xuất ghi nhận tiêu dùng, giá trị đơn vị không đổi, không thuế, không phí phụ, không có chênh lệch và không có giao dịch khác trên hai vật tư. Dữ liệu đầu kỳ đã được đơn vị quản lý lớp chuẩn bị. Đây là hai ca độc lập, không cộng dồn thành một kết quả của một học viên.

### 6.2. Kết quả mong đợi của mỗi người

```text
Tồn cuối = 20 + 30 − 5 = 45 đơn vị
Giá trị tăng do nhận = 30 × 100.000 = 3.000.000 VND
Giá trị giảm do xuất = 5 × 100.000 = 500.000 VND
Thay đổi giá trị tồn ròng = 2.500.000 VND
Giá trị tồn cuối theo giả định = 45 × 100.000 = 4.500.000 VND
```

Bút toán khái quát cho mỗi ca:

| Sự kiện | Nợ | Có |
|---|---|---|
| Nhận 30 đơn vị có định giá | Tồn kho: 3.000.000 VND | Trung gian nhận hàng/hóa đơn: 3.000.000 VND |
| Xuất tiêu dùng 5 đơn vị | Chi phí tiêu dùng, gắn đối tượng được giao: 500.000 VND | Tồn kho: 500.000 VND |

Tên tài khoản mô tả ý nghĩa kinh tế, không phải mã tài khoản dùng chung cho mọi hệ thống. Cách ghi nhận thật cần được kiểm tra theo cấu hình và loại nghiệp vụ của lớp.

### 6.3. Bằng chứng của mỗi học viên

- Dữ liệu vật tư của mình có đơn vị tính và thuộc tính đúng.
- Đơn mua và chứng từ nhận tham chiếu đúng vật tư, đúng lượng 30.
- Chứng từ xuất thuộc lần chạy của mình, đúng lượng 5 và đúng đối tượng chi phí.
- Báo cáo tồn lọc đúng vật tư cho kết quả 45.
- Giá trị và chứng từ kế toán liên quan khớp với các giả định.
- Tệp báo cáo hoặc ảnh bằng chứng có mã học viên, bài và lần chạy để tránh nhầm.

Tổng tồn của hai vật tư là 90, nhưng không dùng số 90 làm kết quả tồn cuối của H017 hoặc H018. Nếu báo cáo đang cộng nhiều vật tư, cần đổi bộ lọc hoặc đọc theo dòng phù hợp.

### 6.4. Nếu hai người dùng chung một vật tư

Giả sử cùng một vật tư có tồn đầu 20, rồi cả hai đều nhận 30 và xuất 5. Tồn chung sẽ là:

```text
20 + 30 − 5 + 30 − 5 = 70 đơn vị
```

Tổng 70 không chứng minh một người làm sai; nó phản ánh tác động của cả hai trên cùng đối tượng. Tuy nhiên, người học sẽ không thể dùng kỳ vọng “tồn cuối 45” để chấm riêng kết quả chỉ bằng số tồn chung.

Nếu không thể tách vật tư, đơn vị tổ chức hoặc đối tượng liên quan, bài phải được thiết kế để đối chiếu theo chứng từ và mức thay đổi của từng người, hoặc được điều phối chạy theo lượt. Không tự sửa tồn về 20 trong khi bạn học vẫn đang thực hiện.

## 7. Cô lập đầu ra trong SAP và ngoài SAP

### 7.1. Báo cáo và bộ lọc

Mỗi lần đối chiếu cần xác nhận các điều kiện chọn: đối tượng, đơn vị tổ chức, ngày, loại trạng thái, tiền tệ và các điều kiện khác theo báo cáo. Dùng số chứng từ hoặc tập chứng từ của lần chạy khi phù hợp.

Lọc theo “người tạo” có thể hỗ trợ nhưng không nên là cách duy nhất. Một giao dịch có thể do tài khoản kỹ thuật, chương trình hoặc người được giao thực hiện; kết quả nghiệp vụ có thể gắn với người dùng khác người đang kiểm tra.

### 7.2. Biến thể và bố cục

Khi ứng dụng hỗ trợ lưu cá nhân, ưu tiên lưu theo phạm vi cá nhân. Nếu dùng biến thể có tên, đặt tên theo quy ước của lớp và không ghi đè mẫu dùng chung.

Đối với báo cáo ABAP có thuộc tính bảo vệ biến thể, cần hiểu đúng chức năng và phạm vi. Tài liệu SAP mô tả thuộc tính Protect Variant để ngăn người khác thay đổi; không nên xem tên riêng của biến thể là cơ chế bảo vệ tự động. [SAP Help — Variant Attributes](https://help.sap.com/docs/ABAP_PLATFORM_NEW/bd833c8355f34e96a6e83096b38bf192/c098038ce58611d194cc00a0c94260a5.html?locale=en-US&state=PRODUCTION&version=202310.latest).

Các ứng dụng khác có mô hình lưu và chia sẻ khác nhau. Hãy kiểm tra lựa chọn cá nhân, công khai hoặc mặc định trước khi lưu.

### 7.3. Tệp xuất và bằng chứng

Đặt tên đủ để nhận diện nội dung, ví dụ:

```text
H017_P2P01_R01_stock_after.xlsx
H017_P2P01_R01_goods_receipt.pdf
H017_P2P01_R01_reconciliation.csv
```

Đây là tên minh họa. Không ghi đè tệp của lần trước nếu cần giữ bằng chứng. Trong tệp nên có thông tin môi trường, phạm vi chọn, thời điểm và tham chiếu chứng từ, vì tên tệp có thể được đổi sau đó.

Chỉ xuất dữ liệu trong phạm vi bài. Nếu một báo cáo vô tình bao gồm chứng từ của cả lớp, cần chỉnh bộ lọc trước khi sử dụng làm bằng chứng của mình.

### 7.4. In, email và các kênh đầu ra

Lưu hoặc hoàn tất một giao dịch có thể kích hoạt đầu ra theo cấu hình. Tùy ứng dụng, đầu ra có thể được xem trước, in hoặc gửi qua kênh khác. Public Edition có các hoạt động quản lý đầu ra tài liệu nghiệp vụ qua in và email. [SAP Help — Output Management](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/d7bd4b5d70d94f09bcf99b221a7a1688.html?locale=en-US).

Đơn vị quản lý lớp cần chuẩn bị kênh nhận hoặc hàng đợi dành cho học tập khi bài có đầu ra. Học viên kiểm tra theo hướng dẫn bài, dùng bản xem trước hoặc đích được cấp, và lưu tham chiếu đầu ra nếu đó là mục tiêu kiểm thử.

Không tự đổi quy tắc xác định đầu ra dùng chung chỉ để chuyển một chứng từ của mình sang nơi khác. Nếu kênh chưa được chuẩn bị, cần báo rõ đối tượng, lần chạy và đầu ra cần kiểm tra để người quản lý môi trường xử lý đúng phạm vi.

### 7.5. Tác vụ nền và tích hợp

Một tác vụ nền hoặc thông điệp tích hợp có thể chọn nhiều dữ liệu hơn thao tác tương tác. Bài cần quy định điều kiện chọn và phạm vi sự kiện.

Nếu dùng khóa sự kiện, nên có phần nhận diện nguồn học tập và lần chạy theo hợp đồng của môi trường. Không thay khóa của một yêu cầu đã xử lý chỉ để “chạy lại” mà chưa xác định tác động cũ. Một lần gửi lại kỹ thuật và một nghiệp vụ mới là hai tình huống khác nhau.

## 8. Cấu hình dùng chung cần được điều phối riêng

Dữ liệu riêng không cô lập được một thay đổi cấu hình có phạm vi rộng. Ví dụ, hai học viên dùng hai vật tư khác nhau nhưng cùng chịu một quy tắc xác định tài khoản hoặc kiểm tra trường. Nếu một người thay quy tắc đó, bài của cả hai có thể đổi kết quả.

Với bài cấu hình, đơn vị quản lý lớp cần chọn phương án phù hợp:

- Môi trường riêng đã được chuẩn bị cho từng người hoặc nhóm.
- Đối tượng cấu hình riêng, nếu sản phẩm hỗ trợ và phạm vi tác động đã được kiểm tra.
- Một đầu mối cấu hình chung với lịch thực hành và bộ giá trị được điều phối.
- Bài chỉ xem và phân tích, sau đó chạy giao dịch trên thiết lập đã chuẩn bị.

Không mặc định thêm tiền tố học viên vào một mã cấu hình là đủ. Có các quan hệ gán, phạm vi tổ chức và phụ thuộc phải được quản lý; một đối tượng sao chép có thể vẫn dùng chung thành phần khác.

Cần ghi giá trị trước, giá trị dự kiến, phạm vi ảnh hưởng và người thực hiện. Nếu có người khác đang sửa cùng đối tượng, dừng thay đổi phần đó và điều phối với đầu mối lớp. Cơ chế khóa của hệ thống không thay thế việc phân công, và không phải mọi ảnh hưởng dùng chung đều được chặn bằng một thông báo khóa.

## 9. Chạy lại bài và giữ lịch sử đúng

### 9.1. Phân biệt xem lại với làm lại

**Xem lại** là mở chứng từ và báo cáo đã có. **Làm lại** có thể tạo thêm chứng từ và tác động mới. Đóng ứng dụng, đăng xuất hoặc mở bằng giao diện khác không tự đặt dữ liệu về điều kiện ban đầu.

Trước khi làm lại, chọn một phương án được bài cho phép:

- Dùng bộ dữ liệu mới với mã lần chạy mới.
- Dùng lại dữ liệu nhưng tính từ số dư và trạng thái hiện tại, nếu mục tiêu bài cho phép.
- Thực hiện các bước đảo hoặc khôi phục nghiệp vụ theo kế hoạch của lớp, rồi đối chiếu lại.
- Chờ môi trường được reset bằng cơ chế đã được quản lý.

### 9.2. Không xóa lịch sử để làm số liệu trông khớp

Một chứng từ đã ghi nhận có thể cần được đảo hoặc điều chỉnh bằng nghiệp vụ phù hợp. Xóa tệp xuất không xóa chứng từ; xóa hoặc sửa một tham chiếu mô tả không hoàn tác tác động tồn kho hay kế toán.

Nếu học viên H017 lỡ nhận 30 hai lần, cần ghi lại cả hai chứng từ và báo đúng tình huống. Không sửa một số dư tổng dùng chung để che chênh lệch, vì có thể làm sai kết quả của người khác và phá liên kết đối chiếu.

### 9.3. Quy ước lần chạy

Mỗi lần chạy nên có:

```text
Mã học viên hoặc nhóm:
Mã bài:
Mã lần chạy:
Môi trường và phạm vi tổ chức:
Dữ liệu được giao:
Mốc số lượng, giá trị và trạng thái ban đầu:
Chứng từ phát sinh:
Đầu ra và vị trí lưu bằng chứng:
Kết quả đối chiếu:
Sai lệch hoặc thao tác ngoài dự kiến:
Cách kết thúc lần chạy:
```

Không đổi tên R01 thành R02 cho các chứng từ cũ rồi coi đó là một lần thực hành độc lập. Nếu tái sử dụng dữ liệu, phải nêu quan hệ với lần trước.

## 10. Quy trình thực hành tránh ảnh hưởng người khác

### Trước khi thực hiện

1. Xác nhận môi trường và bộ dữ liệu được giao.
2. Kiểm tra đối tượng được phép sửa và đối tượng chỉ dùng tham chiếu.
3. Ghi mã bài, mã lần chạy và số liệu ban đầu.
4. Kiểm tra chứng từ hoặc trạng thái cũ có thể ảnh hưởng kết quả.
5. Xác nhận kênh đầu ra, bộ lọc và đích học tập nếu bài có phát sinh.

### Trong khi thực hiện

1. Tìm đối tượng bằng khóa hoặc tham chiếu đã ghi, tránh chọn chỉ theo mô tả gần giống.
2. Kiểm tra người sở hữu dữ liệu hoặc nhóm được giao khi có nghi ngờ.
3. Lưu số chứng từ ngay sau bước ghi nhận.
4. Chỉ dùng phạm vi dữ liệu của bài khi chạy xử lý hàng loạt hoặc báo cáo.
5. Ghi lại sự cố thay vì tự sửa đối tượng của người khác để vượt bước.

### Sau khi thực hiện

1. Đối chiếu chứng từ và kết quả trên các phân hệ liên quan.
2. Xác nhận không có lần ghi nhận bổ sung ngoài ý định.
3. Lưu bằng chứng trong tên hoặc khu vực riêng.
4. Ghi trạng thái kết thúc, kể cả phần còn mở.
5. Đóng phiên sửa không còn dùng và thực hiện bước bàn giao hoặc kết thúc theo hướng dẫn lớp.

## 11. Xử lý các tình huống thường gặp

| Tình huống | Cách xử lý phù hợp |
|---|---|
| Mã vật tư dự kiến đã tồn tại | Kiểm tra bảng phân bổ và chủ sở hữu; không ghi đè hoặc tự đổi thuộc tính |
| Đơn mua có lịch sử nhận ngoài dự kiến | Xác nhận đúng người và lần chạy; tìm chứng từ liên quan trước khi tiếp tục |
| Đối tượng đang được người khác sửa | Liên hệ đầu mối được giao hoặc chuyển sang việc độc lập; không tự gỡ khóa của người khác |
| Báo cáo tổng thay đổi khi mình chưa thao tác | Kiểm tra phạm vi dùng chung, bộ lọc và giao dịch của các bên; không kết luận ngay lỗi hệ thống |
| Hệ thống cấp số khác tài liệu | Dùng số thực tế và lưu đầy đủ tham chiếu; kiểm tra kết quả nghiệp vụ thay vì cố khớp số minh họa |
| Đầu ra tới sai hàng đợi học tập | Ghi tham chiếu, trạng thái và phạm vi; nhờ đầu mối quản lý kiểm tra quy tắc liên quan |
| Lỡ sử dụng dữ liệu người khác | Dừng thao tác trên đối tượng đó, ghi chứng từ và phối hợp xác định cách xử lý |
| Muốn làm lại bài | Xác định mốc mới hoặc cơ chế reset; dùng mã lần chạy và bằng chứng riêng |

Không phải mọi dữ liệu có tên gần giống đều là dữ liệu mẫu bỏ đi. Hệ thống có thể chứa bộ dữ liệu cho bài sau hoặc bộ tham chiếu của cả lớp.

## 12. Bài tập tự kiểm tra

### Đề bài

Học viên H017 và H018 dùng chung nhà máy. Giảng viên đã giao hai vật tư riêng, mỗi vật tư có tồn đầu 20 đơn vị, đơn giá giả định 100.000 VND. Mỗi người cần nhận 30 rồi xuất tiêu dùng 5, không có giao dịch khác.

Có các sự việc sau:

1. H017 nhận đủ 30 nhưng quên lưu số chứng từ.
2. H018 không thấy vật tư của mình khi tìm kiếm, nên định chọn vật tư H017 vì mô tả giống nhau.
3. H017 thấy báo cáo cộng tổng hai vật tư là 75 tại thời điểm H018 đã nhận 30 nhưng chưa xuất; H017 đã hoàn tất cả nhận và xuất.
4. Một người đề nghị reset tồn của cả hai về 20 để chụp lại hình trước bài.
5. H017 muốn chạy lại và định lưu đè các tệp R01 bằng ảnh mới.

Hãy trả lời:

- Cần làm gì ở sự việc 1 để tìm và xác nhận chứng từ của H017?
- H018 nên kiểm tra gì trước khi chọn vật tư?
- Tổng 75 có phù hợp dữ kiện không? Kết quả riêng của mỗi người tại thời điểm đó là bao nhiêu?
- Vì sao không thể tự reset số tồn chung chỉ để chụp hình?
- Đề xuất cách quản lý dữ liệu và đầu ra cho lần chạy tiếp theo.

### Gợi ý tự đối chiếu

**Sự việc 1:** H017 cần tìm lịch sử của đúng đơn mua và vật tư được giao, kiểm tra ngày, lượng 30 và các tham chiếu liên quan. Có thể dùng người tạo như điều kiện hỗ trợ nhưng phải đối chiếu chứng từ và dòng. Sau đó lưu khóa chứng từ đầy đủ vào nhật ký, đồng thời xác nhận chỉ có một lần nhận của ca.

**Sự việc 2:** H018 cần xác nhận mã được cấp, môi trường, phạm vi tổ chức, bộ lọc và trạng thái dữ liệu. Nếu dữ liệu thiếu, báo đầu mối lớp. Không dùng vật tư của H017 chỉ vì mô tả giống nhau.

**Sự việc 3:** H017 có tồn 20 + 30 − 5 = 45. H018 đang có 20 + 30 = 50. Tổng đúng theo dữ kiện là 95, không phải 75. Vì vậy, cần kiểm tra lại bộ lọc, dữ liệu nguồn và chứng từ; không thể giải thích 75 chỉ bằng việc hai người đang ở các bước khác nhau. Kỳ vọng tồn cuối sau khi H018 xuất 5 là 45 cho mỗi người, tổng 90.

**Sự việc 4:** Việc đưa số tồn về 20 có thể làm phát sinh đảo hoặc điều chỉnh, ảnh hưởng chứng từ, giá trị và phần bài đang làm của người khác. Cần một kế hoạch reset được giao hoặc một bộ dữ liệu mới. Ảnh trước bài phải là bằng chứng của trạng thái thật tại thời điểm tương ứng.

**Sự việc 5:** Tạo mã lần chạy tiếp theo, xác định bộ dữ liệu hoặc mốc đầu mới và giữ bằng chứng R01. Tên tệp dùng mã học viên, bài và lần chạy. Các chứng từ mới được ghi vào bảng liên kết riêng; nếu dùng dữ liệu cũ, nêu rõ phụ thuộc và kết quả đầu kỳ.

## 13. Tiêu chí hoàn tất chuẩn bị dữ liệu và đầu ra

Một bài thực hành sẵn sàng khi mỗi người biết đối tượng nào được sửa, dữ liệu nào chỉ dùng chung, điều kiện ban đầu là gì và cách nhận diện kết quả của mình. Các chứng từ do hệ thống cấp phải được ghi lại, báo cáo phải lọc đúng phạm vi, còn đầu ra phải được lưu hoặc gửi đến nơi học tập đã chuẩn bị.

Sau bài, cần truy được từng tác động từ dữ liệu chủ đến chứng từ và bút toán liên quan, phân biệt được lần chạy hiện tại với lần trước và giải thích được mọi sai lệch còn mở. Đó là cơ sở để nhiều người cùng thực hành mà vẫn có kết quả độc lập và có thể kiểm chứng.
