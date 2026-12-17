# Đăng nhập hệ thống đào tạo và xác minh client, vai trò cùng phạm vi tổ chức trước khi thực hành

Đăng nhập thành công chỉ chứng minh hệ thống đã chấp nhận danh tính truy cập. Bạn vẫn cần xác nhận đang ở đúng môi trường đào tạo, đúng tập dữ liệu, đúng vai trò và đúng phạm vi tổ chức của bài học.

Nếu bỏ qua bước này, một thao tác mua hàng có thể sử dụng nhầm nhà máy, một hóa đơn có thể thuộc sai mã công ty hoặc báo cáo chi phí có thể đọc dữ liệu ngoài tình huống. Các chứng từ vẫn có thể được tạo hợp lệ về kỹ thuật nhưng không còn đúng bài thực hành và khó đối chiếu giữa các phân hệ.

Bài học hướng dẫn quy trình chuẩn bị trước khi thực hiện giao dịch. Những mã như C100, P100 hoặc số client trong ví dụ là giả định học tập; phải dùng thông tin được cấp cho lớp học, không xem chúng là giá trị mặc định của SAP.

## 1. Phân biệt những thứ cần xác nhận

| Nội dung | Ý nghĩa | Không được suy thay |
|---|---|---|
| Hệ thống/môi trường | Nơi thực hiện: đào tạo, thử nghiệm hoặc môi trường khác | Tên kết nối do người dùng đặt không tự chứng minh đây là đào tạo |
| Client nếu kiến trúc sử dụng | Ngữ cảnh đăng nhập và tập dữ liệu/cấu hình tương ứng | Không đồng nhất client với mã công ty |
| Tenant hoặc môi trường cloud | Phạm vi dịch vụ và dữ liệu được cấp | Không nhất thiết có ô nhập client trên màn hình đăng nhập |
| Cơ sở dữ liệu công ty của Business One | Dữ liệu công ty mà phiên làm việc đang mở | Không dùng như từ đồng nghĩa với client SAP GUI |
| Người dùng | Danh tính thực hiện thao tác | Đăng nhập bằng một tài khoản khác không tạo cùng dấu vết trách nhiệm |
| Vai trò/quyền | Những tác vụ và dữ liệu người dùng được phép sử dụng | Có menu hoặc ô ứng dụng chưa chứng minh được phép ghi sổ |
| Phạm vi tổ chức | Công ty, nhà máy, kho, tổ chức mua/bán hoặc đối tượng của bài | Giá trị mặc định hoặc nhìn thấy trong danh sách chưa phải giá trị được giao |

Một client có thể có nhiều mã công ty hoặc đơn vị tổ chức theo thiết kế. Ngược lại, một tên doanh nghiệp được hiển thị không cho biết bạn đang đăng nhập đúng môi trường hoặc đúng client.

Đối với hệ thống cloud hoặc Business One, dùng đúng mô hình nhận diện của sản phẩm đang học. Không cố tìm trường client nếu nền tảng không trình bày ngữ cảnh truy cập theo cách đó.

## 2. Chuẩn bị bộ thông tin được cấp

Trước khi mở ứng dụng, cần có đủ những thông tin liên quan đến môi trường của lớp học:

- Tên sản phẩm và loại giao diện được sử dụng.
- Đường dẫn hoặc kết nối đào tạo đã được cung cấp.
- Client, tenant hoặc cơ sở dữ liệu công ty nếu áp dụng.
- Tài khoản cá nhân hoặc tài khoản học viên được giao và cách xác thực.
- Vai trò dự kiến cùng các tác vụ được phép trong bài.
- Mã tổ chức, đối tượng dữ liệu và quy tắc phân chia theo nhóm/học viên.
- Ngày nghiệp vụ, kỳ và trạng thái dữ liệu đầu vào nếu bài yêu cầu.
- Đầu mối hỗ trợ khi đăng nhập hoặc phạm vi không khớp.

Thông tin xác thực được sử dụng theo kênh và quy trình của nơi đào tạo. Không đưa mật khẩu, mã xác thực hoặc dữ liệu truy cập bí mật vào ghi chép bài thực hành hay ảnh bằng chứng.

### Phiếu chuẩn bị mẫu

```text
Bài thực hành:
Sản phẩm/giao diện:
Định danh môi trường đào tạo:
Client/tenant/cơ sở dữ liệu công ty: <chỉ ghi loại có áp dụng>
Người dùng được giao:
Vai trò/tác vụ dự kiến:
Mã công ty:
Nhà máy/kho hoặc phạm vi tương ứng:
Đối tượng dữ liệu được giao:
Ngày nghiệp vụ/kỳ theo bài:
Quy tắc đặt tham chiếu theo học viên:
Người hỗ trợ:
```

Phiếu này giúp so sánh **thông tin được giao** với **thông tin đang quan sát**. Nếu thiếu một dữ kiện quyết định phạm vi thực hành, đề nghị giảng viên hoặc người quản trị xác nhận trước khi tạo chứng từ.

## 3. Đăng nhập theo đúng kiểu giao diện

### 3.1. SAP GUI có màn hình đăng nhập client

Trong bối cảnh SAP GUI được cấu hình cho hệ thống tương ứng, SAP mô tả các thông tin đăng nhập gồm hệ thống, client, người dùng, mật khẩu và ngôn ngữ. Hệ thống có thể yêu cầu đổi mật khẩu ban đầu theo chính sách tại lần đăng nhập đầu tiên. [Nguồn: SAP Help — Logon to an SAP System](https://help.sap.com/docs/PRODUCT_ID/b1c834a22d05483b8a75710743b5ff26/2e20684dea0f4be590b6e5b2ccf5e79a.html).

Thực hiện theo thứ tự:

1. Mở SAP Logon hoặc đường truy cập được cấp cho lớp học.
2. Chọn đúng kết nối được giao; đối chiếu định danh, không chỉ tên mô tả quen thuộc.
3. Nhập hoặc kiểm tra client theo thông tin được cấp. Không giữ nguyên giá trị có sẵn nếu nó không khớp bài.
4. Dùng tài khoản được giao và thực hiện xác thực theo môi trường.
5. Chọn ngôn ngữ được hỗ trợ, phù hợp tài liệu hoặc hướng dẫn lớp học.
6. Đọc thông báo hệ thống liên quan đến bảo trì, thời gian sử dụng hoặc dữ liệu đào tạo.
7. Sau đăng nhập, xác minh lại hệ thống và client từ thông tin phiên làm việc.

Ngôn ngữ hiển thị không chọn thay mã công ty hoặc phạm vi pháp nhân. Việc đổi ngôn ngữ cũng không tự chuyển bản địa hóa hay cách cấu hình nghiệp vụ.

### 3.2. Fiori hoặc giao diện web/cloud

Dùng đúng URL được cấp. Xác thực có thể thông qua hệ thống danh tính và đăng nhập một lần; bạn không nhất thiết thấy các trường như trong SAP GUI.

Sau khi vào giao diện:

1. Xác nhận định danh môi trường/tenant bằng thông tin được hệ thống và lớp học cung cấp.
2. Kiểm tra người dùng đang đăng nhập, nhất là khi trình duyệt đã có phiên cũ.
3. Xác nhận những ứng dụng hoặc không gian làm việc cần cho bài.
4. Kiểm tra phạm vi dữ liệu ở ứng dụng sẽ sử dụng, thay vì suy từ trang chủ.

Một tab cũ có thể vẫn mở môi trường khác. Nếu làm việc với nhiều tab, cần giữ chúng dễ phân biệt và kiểm tra lại định danh trước bước lưu hoặc ghi sổ của bài.

Không tự thêm hoặc sửa tham số trên URL để thử chuyển môi trường khi chưa có thông tin kết nối đúng.

### 3.3. SAP Business One

Dùng đúng đường truy cập hoặc ứng dụng khách được cấp, rồi chọn cơ sở dữ liệu công ty của lớp học theo hướng dẫn môi trường. Tài liệu SAP có bước chọn công ty và đăng nhập trong triển khai Business One cloud tương ứng; cách trình bày cụ thể phụ thuộc giao diện. [Nguồn: SAP Business One Cloud Administrator’s Guide, phần chọn công ty](https://help.sap.com/doc/c9306de2dbeb4e10afbf7682374ce1d4/1.1.22/en-US/SAP_Business_One_Cloud_Administrator%27s_Guide.pdf).

Sau đăng nhập, xác nhận lại công ty/cơ sở dữ liệu đang làm việc và người dùng. Hai cơ sở dữ liệu có tên doanh nghiệp tương tự có thể là hai bộ dữ liệu hoàn toàn khác nhau.

Không áp quy trình chọn client SAP GUI cho Business One. Bài thực hành phải ghi đúng loại thông tin nhận diện của nền tảng đang sử dụng.

## 4. Xác minh môi trường trước khi mở giao dịch tạo mới

Đối chiếu ít nhất ba phần: định danh môi trường, người dùng và ngữ cảnh dữ liệu.

Với S/4HANA sử dụng SAP GUI phù hợp, thông tin **System → Status** và phần chi tiết sản phẩm cài đặt là một nguồn kiểm tra hệ thống/phiên bản. Đường dẫn cụ thể phụ thuộc giao diện và quyền. [Nguồn: SAP Learning — kiểm tra thông tin hệ thống và product versions](https://learning.sap.com/courses/technical-implementation-and-operation-i-of-sap-s-4hana-and-sap-business-suite/understanding-implementation-planning-1).

Với cloud hoặc sản phẩm khác, sử dụng thông tin môi trường và tài khoản tương ứng do hệ thống cung cấp. Nếu màn hình người học không hiển thị đủ, có thể dùng xác nhận của người quản trị có nguồn rõ ràng; không suy từ màu nền hoặc một tên tab.

### Bảng đối chiếu trước thực hành

| Mục | Thông tin được giao | Thông tin quan sát | Kết quả |
|---|---|---|---|
| Môi trường | Định danh đào tạo | Định danh đang mở | Khớp/chưa khớp |
| Client/tenant/cơ sở dữ liệu | Giá trị được cấp | Giá trị phiên hiện tại | Khớp/chưa khớp/không áp dụng |
| Người dùng | Tài khoản học viên | Tài khoản đang đăng nhập | Khớp/chưa khớp |
| Vai trò/tác vụ | Theo bài | Đã xác nhận phạm vi | Đủ/chưa đủ/chưa rõ |
| Tổ chức | Theo bài | Tổ chức trong ứng dụng/dữ liệu | Khớp/chưa khớp |

Nếu môi trường không khớp, dừng việc tạo hoặc sửa chứng từ trong phiên đó và chuyển sang đúng nơi được cấp. Nếu chưa ghi nhận giao dịch, không cần tạo một “giao dịch thử” để chứng minh mình đang ở sai nơi.

Nếu đã phát sinh chứng từ ngoài phạm vi bài, ghi lại định danh và thông báo người phụ trách xử lý. Không tự xóa, hủy hoặc sửa tiếp chỉ để che đi lần thao tác nhầm; cách xử lý phụ thuộc trạng thái chứng từ và tác động liên quan.

## 5. Kiểm tra vai trò bằng tác vụ và phạm vi

Tên vai trò chỉ là một đầu mối. Điều cần xác nhận là tài khoản được phép làm tác vụ nào và trên dữ liệu nào.

| Tác vụ bài học | Phạm vi cần xác nhận |
|---|---|
| Xem đơn mua mẫu | Đúng tổ chức và bộ dữ liệu được giao |
| Tạo hoặc thay đổi đơn mua | Loại thao tác, đối tượng và tổ chức cần thiết |
| Nhận hàng | Đúng nhà máy/kho và loại nghiệp vụ của bài |
| Ghi sổ hóa đơn | Đúng mã công ty, đối tác và quy trình |
| Xem báo cáo chi phí | Đúng đối tượng chi phí, kỳ và các chiều liên quan |
| Hủy hoặc sửa giao dịch | Chỉ khi nằm trong nội dung được giao và có quyền phù hợp |

Trong Public Edition, SAP mô tả vai trò nghiệp vụ cùng các giới hạn theo trường tổ chức như mã công ty hoặc nhà máy. Vì vậy, được gán một vai trò không đồng nghĩa mọi tổ chức đều có quyền như nhau. [Nguồn: SAP — Authorization Concept](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/e818f86038a145a181b9e0e3c3b3f2f0.html).

### 5.1. Phân biệt xem, gợi ý giá trị và ghi

Có thể nhìn thấy một mã tổ chức trong danh sách chọn nhưng không có quyền thực hiện giao dịch cho mã đó. Cũng có thể xem được chứng từ nhưng không sửa hoặc ghi sổ được.

Do đó:

- Dùng dữ liệu mẫu đã được giao để kiểm tra truy cập xem.
- Đối chiếu quyền tác vụ với hướng dẫn lớp học hoặc xác nhận người quản trị.
- Thực hiện tạo/ghi sổ khi đó chính là bước bài học đã được giao, không dùng để dò quyền trước khi xác định phạm vi.

Không kết luận tài khoản thiếu quyền chỉ từ một lỗi. Chức năng có thể chưa thuộc phạm vi, dữ liệu chưa đủ điều kiện hoặc chứng từ đang ở trạng thái không cho phép thao tác.

### 5.2. Khi thiếu ứng dụng hoặc bị từ chối

Ghi lại:

```text
Môi trường và người dùng:
Ứng dụng/thao tác cần thực hiện:
Phạm vi tổ chức:
Đối tượng/chứng từ mẫu:
Thông báo chính xác:
Thời điểm:
Kết quả mong đợi theo bài:
```

Gửi thông tin đến đầu mối hỗ trợ được chỉ định. Người phụ trách quyền xác định phần cần bổ sung; người học không tự cấp vai trò hoặc dùng tài khoản người khác để vượt qua lỗi.

Nếu giảng viên thay đổi vai trò đào tạo, kiểm tra lại ứng dụng và phạm vi sau khi thay đổi theo hướng dẫn. Không coi việc có thêm một ô ứng dụng là bằng chứng mọi quyền nghiệp vụ đã đầy đủ.

## 6. Xác minh phạm vi tổ chức trong từng giao dịch

Một tài khoản có thể dùng nhiều tổ chức. Bài thực hành cần chọn đúng tổ hợp, không chỉ từng mã riêng lẻ.

| Phạm vi | Cần hiểu trong bài |
|---|---|
| Mã công ty | Phạm vi kế toán mà giao dịch thuộc về |
| Nhà máy | Phạm vi vận hành có liên quan đến mua, tồn hoặc sản xuất |
| Kho/vị trí lưu trữ theo mô hình đang dùng | Nơi ghi nhận hoặc theo dõi lượng |
| Tổ chức mua hàng | Phạm vi xử lý mua theo thiết kế |
| Tổ chức bán hàng và các chiều bán liên quan | Phạm vi xử lý đơn bán/giao dịch bán |
| Đối tượng chi phí | Nơi tập hợp hoặc phân tích chi phí của tình huống |

Các khái niệm và mức tổ chức phải dùng theo nền tảng cụ thể. Ví dụ, không mặc định mọi hệ thống có cùng tổ hợp trường như một môi trường S/4HANA.

### 6.1. Kiểm tra mối quan hệ, không chỉ sự tồn tại

C100 có trong danh sách và P100 có trong danh sách chưa chứng minh P100 thuộc phạm vi đúng cho giao dịch C100. Cần dữ liệu mẫu hoặc hướng dẫn tổ chức đã xác nhận cho bài.

Tương tự, một vật tư tồn tại chưa chứng minh nó đã có đủ dữ liệu để sử dụng tại nhà máy, kho hoặc phạm vi mua đang chọn. Một nhà cung cấp tồn tại chưa chứng minh đủ điều kiện thực hiện trong mã công ty của bài.

### 6.2. Kiểm tra giá trị mặc định

Giá trị mặc định có thể đến từ thiết lập người dùng, lần thao tác trước, mẫu chứng từ hoặc logic ứng dụng. Nó giúp thao tác nhanh nhưng không thay cho kiểm tra.

Trước khi lưu chứng từ, đối chiếu các trường quyết định phạm vi. Khi một trường không thể sửa vì quan hệ từ chứng từ tham chiếu, hãy kiểm tra nguồn tham chiếu; không cố đổi trường khác để tạo cảm giác tổ hợp đã đúng.

### 6.3. Không đổi ngày hoặc tổ chức chỉ để bỏ qua lỗi

Nếu kỳ của bài chưa mở hoặc tài khoản không có quyền cho C100, không tự chuyển sang một công ty khác hoặc một ngày khác để giao dịch chạy được. Kết quả sẽ không còn cùng điều kiện kiểm thử.

Cần xác nhận ngày nghiệp vụ, kỳ và phạm vi được phép với người phụ trách. Sau khi dữ kiện được điều chỉnh hợp lệ, ghi lại thay đổi để phần đối chiếu vẫn có ý nghĩa.

## 7. Tình huống chuẩn bị bài mua hàng

### 7.1. Dữ liệu được giao

Giả sử lớp học sử dụng một môi trường S/4HANA có SAP GUI. Thông tin giả định:

| Mục | Giá trị cho bài |
|---|---|
| Môi trường đào tạo | TRN-A |
| Client | 210 |
| Người dùng | Tài khoản học viên được cấp riêng |
| Mã công ty | C100 |
| Tổ chức mua | O100 |
| Nhà máy / kho | P100 / K01 |
| Nhà cung cấp / vật tư | NCC01 / VT01 |
| Quyền/tác vụ | Xem dữ liệu mẫu, tạo đơn mua, nhận hàng và xem kết quả kế toán theo bài |

Số 210 chỉ là dữ kiện giả định trong tình huống. Không dùng nó để đăng nhập hệ thống thực khi bạn chưa được cấp thông tin tương ứng.

Bài yêu cầu mua nhập kho 10 chiếc VT01, đơn giá 100.000 VND/chiếc. Giả định không có thuế, phí, ngoại tệ hoặc chênh lệch giá; giá trị nhập kho bằng số lượng nhân đơn giá. Người học chưa được giao bước ghi sổ hóa đơn trong phần thực hành này.

### 7.2. Ba khác biệt được phát hiện trước khi tạo đơn

1. Kết nối đang mở là TRN-A nhưng client hiện tại là 220, khác client 210 của bài.
2. Sau khi vào đúng client, ứng dụng mặc định nhà máy P200 thay vì P100.
3. Người dùng xem được NCC01 nhưng chưa xác nhận vật tư có dữ liệu hợp lệ tại P100.

Cách xử lý:

- Chuyển sang client đúng theo hướng dẫn, rồi xác minh lại phiên làm việc.
- Đổi phạm vi sang tổ hợp C100/O100/P100/K01 được bài giao và kiểm tra quan hệ hợp lệ.
- Xem dữ liệu vật tư mẫu trong phạm vi được phép; nếu dữ liệu thiếu, báo người phụ trách chuẩn bị dữ liệu.

Không tạo đơn ở client 220 rồi xem đó là kết quả của bài client 210. Cũng không dùng P200 chỉ vì màn hình đã điền sẵn.

### 7.3. Phiếu sẵn sàng trước giao dịch

| Điều kiện | Bằng chứng | Kết luận |
|---|---|---|
| Đúng TRN-A, client 210 | Thông tin phiên làm việc | Đạt |
| Đúng tài khoản học viên | Người dùng đang đăng nhập | Đạt |
| Có tác vụ cần cho phần được giao | Phạm vi vai trò được xác nhận | Đạt |
| Đúng C100/O100/P100/K01 | Hướng dẫn và dữ liệu tổ chức của bài | Đạt |
| NCC01, VT01 đủ điều kiện | Dữ liệu mẫu đã được xác nhận | Đạt |
| Đúng ngày/kỳ của bài | Dữ kiện được cấp | Đạt |

Khi các điều kiện đạt, người học mới thực hiện bước tạo đơn và nhận hàng trong phạm vi được giao.

### 7.4. Vì sao việc xác minh này ảnh hưởng bút toán?

Theo giả định của tình huống, nhận đủ 10 chiếc tạo giá trị 1.000.000 VND. Tác động kế toán minh họa:

| Tài khoản theo chức năng | Nợ | Có |
|---|---:|---:|
| Hàng tồn kho | 1.000.000 | — |
| Trung gian nhận hàng/nhận hóa đơn, gọi tắt GR/IR | — | 1.000.000 |

Các số hiệu tài khoản cụ thể phụ thuộc thiết kế. Tạo đơn mua trong tình huống này chưa làm phát sinh bút toán sổ cái thực tế.

Nếu chọn sai nhà máy hoặc kho, lượng có thể vào sai nơi theo dõi. Nếu chọn sai mã công ty, phạm vi kế toán không còn đúng bài. Nếu chọn sai vật tư hoặc thuộc tính liên quan, việc định giá và xác định tài khoản có thể khác.

Do phần được giao chưa có hóa đơn, không kỳ vọng công nợ phải trả từ hóa đơn xuất hiện sau bước nhận này. Việc người học có thể mở ứng dụng hóa đơn không làm mở rộng phạm vi bài được giao.

## 8. Kiểm tra trước bước lưu hoặc ghi sổ

Bước đăng nhập và bước ghi sổ có thể cách nhau một thời gian. Trước hành động tạo tác động, rà lại những dữ kiện có thể đã thay đổi trong phiên.

```text
Tôi đang ở đúng môi trường và ngữ cảnh dữ liệu của bài.
Tài khoản đúng người được giao thực hành.
Công ty, nhà máy/kho hoặc phạm vi tương ứng đúng.
Vật tư, đối tác và chứng từ tham chiếu đúng bộ dữ liệu.
Số lượng, đơn vị, giá và ngày nghiệp vụ đúng đề.
Hành động nằm trong bước thực hành đã được giao.
Tôi biết phải kiểm tra chứng từ và kết quả nào sau hành động.
```

Đây là rà soát dữ liệu thao tác, không phải yêu cầu một lượt phê duyệt bổ sung cho mọi giao dịch của bài. Khi môi trường và phạm vi đã được xác nhận, thực hiện các bước được giao theo hướng dẫn.

Nếu dữ liệu mẫu được nhiều học viên dùng chung, tuân thủ mã tham chiếu hoặc phân vùng dữ liệu của lớp học. Không sửa trực tiếp chứng từ của học viên khác để làm lại ca của mình.

## 9. Xử lý các sự cố thường gặp

| Hiện tượng | Kiểm tra đầu tiên | Hành động phù hợp |
|---|---|---|
| Không đăng nhập được | Đúng kết nối, client/ngữ cảnh và tài khoản được cấp chưa? | Dùng quy trình hỗ trợ tài khoản; không dò nhiều giá trị khác nhau |
| Vào được nhưng dữ liệu mẫu không có | Đúng client/tenant/cơ sở dữ liệu và phạm vi lọc chưa? | Xác nhận môi trường và dữ liệu được cấp |
| Có ứng dụng nhưng không sửa được | Tác vụ, trạng thái và phạm vi quyền có đúng không? | Thu thông báo và chuyển người phụ trách phù hợp |
| Không thấy ứng dụng theo tài liệu | Đúng phiên bản, phạm vi và nội dung vai trò chưa? | Xác minh điều kiện, không tự cấp quyền rộng |
| Thấy nhiều công ty/nhà máy | Bài giao tổ hợp nào? | Chọn đúng mã được giao; không thử tạo giao dịch ở mã khác |
| Giá trị mặc định khác đề | Nguồn mặc định và phạm vi đang chọn | Sửa theo dữ kiện đã xác nhận hoặc báo điểm mâu thuẫn |
| Kỳ không cho ghi sổ | Ngày/kỳ của bài và cấu hình môi trường | Xác nhận với người phụ trách, không tự chọn ngày để vượt lỗi |
| Dữ liệu bị khóa hoặc đã thay đổi | Có học viên khác đang dùng cùng đối tượng không? | Theo quy tắc phân chia dữ liệu của lớp học |
| Phiên hết hạn | Có thao tác chưa lưu hoặc chứng từ đã được tạo không? | Đăng nhập lại đúng ngữ cảnh và kiểm tra trạng thái trước khi làm lại |

Sau mất kết nối, đừng mặc định lần ghi sổ trước đã thất bại. Kiểm tra định danh hoặc trạng thái chứng từ qua dữ liệu được phép xem trước khi lặp hành động, để tránh tạo hai giao dịch cho một lần thực hành.

## 10. Ghi bằng chứng đủ dùng

Bằng chứng chuẩn bị nên ngắn và có thể đối chiếu:

- Định danh môi trường cùng client/tenant/cơ sở dữ liệu áp dụng.
- Tài khoản hoặc mã học viên theo quy tắc lớp học.
- Phạm vi tổ chức và đối tượng dữ liệu của bài.
- Tác vụ được xác nhận và điểm thiếu nếu có.
- Ngày, giờ kiểm tra và trạng thái sẵn sàng.

Sau thực hành, bổ sung số chứng từ, số dòng, phạm vi tổ chức và kết quả lượng/giá trị. Không dùng một ảnh thông báo “thành công” làm bằng chứng duy nhất của quy trình liên phân hệ.

Nếu cần ảnh màn hình để hỗ trợ lỗi, chọn phần thể hiện định danh cần thiết, thao tác và thông báo; không đưa thông tin xác thực vào ảnh. Dùng kênh hỗ trợ được lớp học chỉ định.

### Mẫu báo thiếu điều kiện

```text
Bài thực hành: Nhận hàng VT01.
Môi trường: TRN-A; client: 210.
Phạm vi cần dùng: C100 / O100 / P100 / K01.
Tác vụ: Nhận hàng cho dòng đơn mua được giao.
Hiện tượng: <nguyên văn thông báo hoặc mô tả cụ thể>.
Đã xác nhận: môi trường, tài khoản, tổ chức và chứng từ tham chiếu.
Chưa xác nhận: <quyền hoặc dữ liệu còn thiếu>.
Đề nghị kiểm tra: <mục rõ ràng, không gửi mật khẩu>.
```

## 11. Kết thúc phiên thực hành

Trước khi đăng xuất:

1. Ghi lại những chứng từ đã tạo và kết quả đối chiếu của bài.
2. Xác định có bản nháp hoặc thao tác chưa lưu không; xử lý theo hướng dẫn bài.
3. Đóng các giao dịch không còn dùng và đăng xuất theo chức năng của ứng dụng.
4. Nếu bài cần để lại dữ liệu cho bước tiếp theo, giữ trạng thái đó và ghi rõ, không tự hủy để “dọn sạch”.

Trong SAP GUI, tài liệu SAP nêu chức năng **System → Log Off** để kết thúc các phiên hệ thống liên quan theo thông báo của ứng dụng. Với giao diện web hoặc ứng dụng khác, dùng chức năng đăng xuất phù hợp môi trường. [Nguồn: SAP Help — Logging Off](https://help.sap.com/docs/PRODUCT_ID/b1c834a22d05483b8a75710743b5ff26/2e20684dea0f4be590b6e5b2ccf5e79a.html).

Đóng tab hoặc cửa sổ không luôn có cùng ý nghĩa với đăng xuất. Tuân thủ cách kết thúc phiên mà môi trường đào tạo cung cấp, nhất là khi dùng máy hoặc trình duyệt dùng chung.

## 12. Bài tập tự kiểm tra

Giảng viên giao một môi trường cloud đào tạo có định danh TRN-B, tài khoản học viên của bạn, mã công ty C200 và nhà máy P200. Bài chỉ yêu cầu xem đơn mua mẫu và báo cáo lượng còn nhận.

Sau khi mở liên kết, bạn thấy:

- Trình duyệt đã đăng nhập một tài khoản khác từ buổi học trước.
- Có hai tab tên tương tự, một tab chưa xác nhận môi trường.
- Danh sách gợi ý có C100 và C200.
- Bạn xem được đơn mua nhưng nút thay đổi không hoạt động.

Hãy trả lời trước khi xem phần đối chiếu:

1. Việc đầu tiên cần xác nhận và sửa là gì?
2. Có cần tìm hoặc nhập client như SAP GUI không?
3. Nhìn thấy C100 có cho phép dùng nó thay C200 của bài không?
4. Nút thay đổi không hoạt động có phải một lỗi cần cấp thêm quyền không?
5. Những thông tin nào đủ để ghi nhận bạn đã sẵn sàng xem dữ liệu?

### Tự đối chiếu

Cần dùng đúng tài khoản được giao và xác nhận tab/môi trường TRN-B trước khi mở dữ liệu của bài. Thực hiện đăng xuất/chuyển tài khoản theo cách của môi trường, rồi kiểm tra lại danh tính phiên hiện tại.

Không tự áp trường client của SAP GUI cho một môi trường cloud không sử dụng cách đăng nhập đó. Xác nhận đúng tenant hoặc định danh môi trường được cấp.

C200 và P200 là phạm vi bài; nhìn thấy C100 trong danh sách không thay đổi dữ kiện này. Việc không sửa được chứng từ không phải lỗi cần mở quyền nếu bài chỉ yêu cầu xem và tài khoản đáp ứng tác vụ đó.

Bằng chứng sẵn sàng gồm môi trường TRN-B đã xác nhận, tài khoản đúng, phạm vi C200/P200, đơn mua mẫu đúng và khả năng xem báo cáo theo yêu cầu. Không cần tạo hoặc sửa một giao dịch để chứng minh quyền xem.

## 13. Tiêu chí sẵn sàng thực hành

Bạn đã sẵn sàng khi có thể chỉ ra đúng môi trường, ngữ cảnh dữ liệu, danh tính, tác vụ và phạm vi tổ chức của bài; đồng thời bộ dữ liệu đầu vào đã đủ điều kiện cho bước được giao.

Nếu một phần chưa khớp, ghi rõ phần đó và cách xác nhận trước khi tạo tác động. Khi các điều kiện đã khớp, thực hiện bài và đối chiếu chứng từ, số lượng, giá trị cùng bút toán theo phạm vi. Thói quen này giúp kết quả thực hành có thể tái hiện và giải thích được, thay vì chỉ có một chuỗi thao tác chạy thành công trên một môi trường chưa được nhận diện rõ.